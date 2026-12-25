"""Website-only CasePrep v1.1 packet SSE engine.

Parallel 10-pipeline fan-out streaming sections as they complete. The
non-stream ``run_caseprep_web_v1_1`` engine is untouched; this module reuses
its bounded-threadpool helpers. Nothing here is reachable from the legacy
``/case-prep`` route consumed by iOS.
"""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

from caseprep import schemas_v1_1_packet as protocol
from caseprep.config import CasePrepConfig
from caseprep.engines.v1_1_web import (
    _bounded_thread_call,
    _failed_pipeline,
    _safe_pipeline,
)
from caseprep.pipelines import packet_sections
from caseprep.pipelines.approach_prep import build_approach_prep
from caseprep.services import ai_fallback, curated_content_store, procedure_resolver
from caseprep.services.case_identity_v1_1 import build_case_identity, enrich_refined_query
from caseprep.services.caseprep_assembler_v1_1 import collect_sources, high_yield_items
from caseprep.services.rag_retrieval import retrieve_case_qas

# Enrichment decorates a certified payload, but for an uncovered procedure it
# *is* the anatomy / operative flow / postop content. A full gap-fill
# pass (7 sections + pedagogy for 15 questions) measures ~25s, so the tighter
# budget silently emptied seven sections of every uncertified packet. The
# header and pimp questions still stream at ~3s, so the extra budget only
# delays below-the-fold content. Both values are overridable.
ENRICHMENT_TIMEOUT_SECONDS = float(os.getenv("CASEPREP_V1_1_ENRICHMENT_TIMEOUT", "8"))
ESSENTIALS_TIMEOUT_SECONDS = float(os.getenv("CASEPREP_ESSENTIALS_TIMEOUT", "12"))
ENRICHMENT_GAP_FILL_TIMEOUT_SECONDS = float(
    os.getenv("CASEPREP_V1_1_ENRICHMENT_GAP_FILL_TIMEOUT", "30")
)

_PROCEDURE_TYPE_KEYWORDS = (
    ("arthroplasty", ("arthroplasty", "replacement", "tha", "tka")),
    ("arthroscopy", ("arthroscop", "acl", "portal")),
    ("fracture_fixation", ("orif", "fracture", "nail", "pinning", "fixation")),
    ("release_or_decompression", ("release", "decompression", "fasciotomy")),
    ("reconstruction", ("reconstruction", "repair", "transfer", "fusion", "osteotomy")),
)

_DIFFICULTY_BY_TYPE = {
    "arthroplasty": "intermediate",
    "arthroscopy": "intermediate",
    "fracture_fixation": "intermediate",
    "release_or_decompression": "foundational",
    "reconstruction": "advanced",
}

_PGY_BY_TYPE = {
    "release_or_decompression": "MS4-PGY2",
    "arthroscopy": "PGY2-PGY4",
    "fracture_fixation": "PGY1-PGY3",
    "arthroplasty": "PGY2-PGY4",
    "reconstruction": "PGY3-PGY5",
}


def _procedure_type(slug: str, display_name: str) -> str:
    blob = f"{slug} {display_name}".lower()
    for label, keywords in _PROCEDURE_TYPE_KEYWORDS:
        if any(keyword in blob for keyword in keywords):
            return label
    return "general"


def build_packet_header(
    identity: Dict[str, Any], payload: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """Deterministic above-the-fold header; enrichment may refine estimates."""
    slug = identity.get("canonical_slug") or ""
    display_name = identity.get("canonical_name") or identity.get("requested_case") or ""
    procedure_type = _procedure_type(slug, display_name)
    review = (payload or {}).get("review") or {}
    certified = review.get("status") == "agent_reviewed"

    focus: List[str] = []
    if payload:
        for structure in (payload.get("structures_at_risk") or [])[:3]:
            if isinstance(structure, dict):
                name = str(structure.get("structure") or structure.get("name") or "").strip()
                if name:
                    focus.append(name)
        if not focus:
            focus = [str(z).split(":")[0].strip() for z in (payload.get("danger_zones") or [])[:3]]

    specialty = identity.get("specialty")
    region = identity.get("region")
    try:
        from procedure_registry import SLUG_TO_DEF

        definition = SLUG_TO_DEF.get(slug)
        if definition is not None:
            specialty = specialty or definition.specialty
            region = region or definition.body_region
    except Exception:
        pass

    return {
        "display_name": display_name,
        "certified": certified,
        "review_status": review.get("status") or "unreviewed",
        "review_label": review.get("label") or ("Agent reviewed" if certified else "Unreviewed"),
        "legacy_certification_migrated": bool(review.get("legacy_certification_migrated")),
        "approach_coverage": (payload or {}).get("approach_coverage") or {},
        "procedure_type": procedure_type,
        "difficulty": _DIFFICULTY_BY_TYPE.get(procedure_type, "intermediate"),
        "pgy_level": _PGY_BY_TYPE.get(procedure_type, "PGY1-PGY3"),
        "est_prep_minutes": 25 if certified else 20,
        "common_attending_focus": focus,
        "specialty": specialty,
        "region": region,
    }


def _section_meta(result: Dict[str, Any]) -> Dict[str, Any]:
    items = result.get("items") or []
    sources = {item.get("source") for item in items if item.get("source")}
    source = sources.pop() if len(sources) == 1 else ("mixed" if sources else "curated")
    confidences = [item.get("confidence") for item in items if item.get("confidence")]
    return {
        "source": source,
        "confidence": round(min(confidences), 3) if confidences else None,
        "generated_field_paths": [
            f"items[{index}]" for index, item in enumerate(items) if item.get("generated")
        ],
    }


def _merge_pimp_questions(
    curated: List[Dict[str, Any]], retrieved: List[Dict[str, Any]], limit: int = 15,
    *, prompt: str = "", prioritize_prompt: bool = False,
) -> List[Dict[str, Any]]:
    """Exact approach/curated questions first, then deduped RAG backfill."""
    from caseprep.services.rag_retrieval import _near_duplicate

    merged: List[Dict[str, Any]] = []
    for entry in curated:
        merged.append({**entry, "rank": len(merged) + 1})
    for entry in retrieved:
        if any(_near_duplicate(entry["question"], kept["question"]) for kept in merged):
            continue
        merged.append({**entry, "source": "rag", "rank": len(merged) + 1})
        if len(merged) >= limit:
            break
    if prioritize_prompt:
        from caseprep.services.prompt_understanding import lexical_terms

        prompt_terms = lexical_terms([prompt])
        merged.sort(
            key=lambda item: len(
                prompt_terms & lexical_terms([item.get("question", ""), item.get("answer", "")])
            ),
            reverse=True,
        )
        for index, entry in enumerate(merged):
            entry["rank"] = index + 1
    return merged[:limit]


def _option_from_match(prompt: str, match: Dict[str, Any]) -> Dict[str, Any]:
    """A clarification option whose prompt is the typed text plus the choice."""
    from procedure_registry import with_procedure_choice

    # Resolver suggestions use "name" (e.g. "Open Carpal Tunnel Release");
    # registry fuzzy suggestions use "display_name".
    name = match.get("name") or match.get("display_name")
    if not name:
        chosen = None
    elif match.get("entity_kind") == "approach":
        chosen = f"{prompt} using the {name}"
    else:
        chosen = with_procedure_choice(prompt, name)
    return {"label": name or match.get("slug"), "prompt": chosen}


async def stream_caseprep_packet(
    prompt: str, *, openai_client: Any, config: Optional[CasePrepConfig] = None,
    policy_version: str = "v1.1",
) -> AsyncIterator[bytes]:
    started = time.monotonic()
    cfg = config or CasePrepConfig.from_env()
    packet_id = uuid.uuid4().hex
    yield protocol.meta_event(packet_id)
    yield protocol.progress_event("connecting", "Starting case preparation", 2, 8)

    from caseprep.services.case_briefs import approach_options, split_show_all

    prompt, show_all = split_show_all(prompt)
    if not prompt:
        yield protocol.error_event("Please enter a case description.")
        return

    warnings: List[str] = []
    pipeline_status: Dict[str, Any] = {}

    # ── Preflight: cached resolution + query refinement in parallel ──────────
    async def resolve_case() -> Dict[str, Any]:
        try:
            return await _bounded_thread_call(
                procedure_resolver.resolve_procedure_safe, prompt, openai_client
            )
        except Exception as exc:
            warnings.append(f"Procedure resolution degraded: {exc}")
            return {
                "procedure_slug": None,
                "canonical_display_name": "",
                "match_method": "none",
                "confidence": 0.0,
            }

    async def refine_case() -> Dict[str, Any]:
        try:
            return await _bounded_thread_call(ai_fallback.refine_prompt, prompt)
        except Exception as exc:
            warnings.append(f"Query refinement degraded: {exc}")
            return {"search_text": prompt, "raw_prompt": prompt}

    # Resolution alone gates the header (alias hits are cached and fast). The
    # LLM query refiner runs concurrently with the pipeline fan-out — only the
    # Pocket Pimped retrieval waits on it, so above-the-fold never blocks on a
    # GPT call. Registry-backed enrichment supplies specialty/region for the
    # identity deterministically.
    preflight_started = time.monotonic()
    yield protocol.progress_event("resolving", "Identifying the procedure", 8, 24)
    resolve_task = asyncio.create_task(resolve_case())
    while not resolve_task.done():
        done, _ = await asyncio.wait({resolve_task}, timeout=2.0)
        if done:
            break
        yield protocol.progress_event(
            "resolving",
            "Still identifying the best procedure match",
            8,
            24,
            elapsed_ms=int((time.monotonic() - started) * 1000),
            heartbeat=True,
        )
    resolved = await resolve_task
    refine_task = asyncio.create_task(refine_case())
    refined = enrich_refined_query({"search_text": prompt}, resolved, prompt)
    identity = build_case_identity(prompt, resolved, refined)
    preflight_ms = int((time.monotonic() - preflight_started) * 1000)

    if identity["requires_clarification"] and policy_version != "v1.2":
        refine_task.cancel()
        yield protocol.clarification_event(
            identity,
            identity.get("clarification_reason") or "Choose a surgical approach.",
            [
                _option_from_match(prompt, match)
                for match in (resolved.get("suggested_matches") or [])
                if isinstance(match, dict)
            ],
        )
        yield protocol.done_event(
            {},
            {"preflight_ms": preflight_ms, "total_ms": int((time.monotonic() - started) * 1000)},
            warnings,
        )
        return

    payload = (
        curated_content_store.get_certified_payload(identity["canonical_slug"])
        if identity["canonical_slug"]
        else None
    )
    provider_mode = cfg.approach_provider_mode
    pilot_slugs = {s.strip() for s in cfg.approach_graph_pilot_procedures.split(",") if s.strip()}
    if provider_mode == "approved_graph" and pilot_slugs and identity["canonical_slug"] not in pilot_slugs:
        provider_mode = "shadow"
    graph_response = None
    if provider_mode not in {"local", "shadow", "approved_graph"}:
        raise ValueError("Invalid CASEPREP_APPROACH_PROVIDER_MODE")
    if provider_mode in {"shadow", "approved_graph"}:
        from caseprep.services.approach_graph_provider import get_graph_provider
        graph_response = await get_graph_provider().fetch(identity["canonical_slug"] or "")
        pipeline_status["approach_graph"] = {
            "status": graph_response["status"], "duration_ms": graph_response["duration_ms"],
            "candidate_count": len(graph_response["candidates"]),
            "reason": graph_response.get("reason"), "mode": provider_mode,
        }
    approach_prep = build_approach_prep(
        prompt, identity["canonical_slug"] or "", payload,
        graph_response=graph_response if provider_mode == "approved_graph" else None,
    )
    if provider_mode == "shadow":
        shadow = build_approach_prep(prompt, identity["canonical_slug"] or "", None, graph_response=graph_response)
        pipeline_status["approach_graph"]["selection_matches"] = (
            shadow["decision"].get("selected_approach_id") == approach_prep["decision"].get("selected_approach_id")
        )
    # Ask the user to pick only when there is something to pick. With no eligible
    # approach (e.g. a procedure whose mappings are all still under review) a
    # clarification with zero options is a dead end, so build the packet without
    # approach content instead: pimp questions, Essentials and any AI draft still serve.
    if (
        provider_mode == "approved_graph"
        and not approach_prep["coverage"].get("approach_id")
        and approach_prep["decision"].get("approaches")
    ):
        refine_task.cancel()
        decision = approach_prep["decision"]
        yield protocol.clarification_event(identity, "Which approach are you using?", approach_options(
            identity["canonical_slug"], prompt, decision["approaches"], show_all))
        warnings.append(graph_response.get("reason") or decision["selection_reason"])
        yield protocol.done_event(pipeline_status,
            {"preflight_ms": preflight_ms, "total_ms": int((time.monotonic()-started)*1000)}, warnings)
        return
    # A certified payload written for one corridor must not ride along with another.
    from caseprep.services.approach_payload_gate import gate_payload_to_approach
    payload = gate_payload_to_approach(payload, approach_prep)
    if (payload or {}).get("approach_gate"):
        warnings.append("certified_payload_withheld_for_other_approach")
    payload = packet_sections.payload_from_approach_prep(payload, approach_prep) or payload
    approach_decision = approach_prep["decision"]
    if identity["canonical_slug"] == "tha_posterior" and not approach_decision.get("selected_approach_id"):
        # The legacy routing ID must not imply an approach before it is chosen.
        identity["canonical_name"] = "Total Hip Arthroplasty"
    header = build_packet_header(identity, payload)
    if provider_mode == "approved_graph":
        header["certified"] = False
        header["source_approval"] = approach_prep["coverage"].get("effective_approval")
    header["approach_coverage"] = approach_decision.get("coverage") or {}
    yield protocol.header_event(identity, header)
    pipeline_status["approach_prep"] = {
        "status": approach_prep["status"],
        "item_count": sum(
            len(section.get("items") or [])
            for section in approach_prep["sections"].values()
        ),
        "question_count": len(approach_prep["questions"]),
        "duration_ms": approach_prep["duration_ms"],
        "selection_reason": approach_decision.get("selection_reason"),
        "packet_hash": approach_prep["coverage"].get("packet_hash"),
        "emitted_claim_count": len({c for section in approach_prep["sections"].values() for item in section.get("items", []) for c in item.get("claim_ids", [])}),
    }
    if approach_decision.get("approaches"):
        yield protocol.section_event(
            "approach_decision",
            status="complete",
            payload=approach_decision,
            source="curated",
            confidence=None,
        )
        if approach_decision.get("status") == "choice_required":
            warnings.append(str(approach_decision.get("message") or "Approach confirmation is needed."))
    for section_id in (
        "approach_quick_brief",
        "approach_exposure",
        "approach_safety",
        "approach_strategy",
    ):
        result = approach_prep["sections"].get(section_id) or {}
        if result.get("items"):
            yield protocol.section_event(
                section_id,
                status="complete",
                items=result["items"],
                source="approach_library",
                confidence=_section_meta(result)["confidence"],
                duration_ms=result.get("duration_ms", 0),
            )
    if approach_prep.get("sources") or approach_prep["coverage"].get("approach_id"):
        yield protocol.section_event(
            "approach_sources",
            status="complete",
            payload={
                "coverage": approach_prep["coverage"],
                "sources": approach_prep.get("sources") or [],
            },
            source="approach_library",
            duration_ms=approach_prep["duration_ms"],
        )
    from caseprep.pipelines.approach_prep import further_reading_resources

    reading_resources = further_reading_resources(approach_prep)
    if reading_resources:
        yield protocol.section_event(
            "further_reading",
            status="complete",
            payload={
                "resources": reading_resources,
                "approach_id": approach_prep["coverage"].get("approach_id"),
                "approach_name": approach_prep["coverage"].get("approach_name"),
            },
            source="trusted_recommendations",
            confidence=1.0,
            duration_ms=approach_prep["duration_ms"],
        )
    yield protocol.progress_event(
        "assembling", "Loading the case essentials", 24, 38,
        elapsed_ms=int((time.monotonic() - started) * 1000),
    )

    essentials_task: Optional[asyncio.Task[Any]] = None
    # An uncertified procedure with an AI draft gets its Essentials from the
    # draft (added by the v1.2 layer), so skip the live synthesis call.
    from caseprep.services.ai_draft_packets import has_draft
    from caseprep.services.case_briefs import has_brief

    slug = identity.get("canonical_slug")
    uses_ai_draft = (
        policy_version == "v1.3"
        and not header.get("certified")
        and (has_brief(slug) or has_draft(slug))
    )
    if policy_version == "v1.3" and not uses_ai_draft:
        from caseprep.services.essentials_v1_3 import generate_essentials

        essentials_task = asyncio.create_task(
            asyncio.to_thread(
                generate_essentials,
                identity=identity,
                payload=payload,
                approach_prep=approach_prep,
                openai_client=openai_client,
                model=cfg.v1_1_model,
            )
        )

    # Cross-section de-dup: highlight blocks (below) claim a fact by its
    # framing-independent ``_dedup_key``; the fuller body sections then suppress
    # any item that repeats a claimed fact so it is shown once (highlights win).
    claimed_dedup_keys: set[str] = set()

    def _suppress_body_dupes(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not (cfg.enable_v1_1_dedup and claimed_dedup_keys):
            return items
        return [i for i in items if i.get("_dedup_key") not in claimed_dedup_keys]

    # ── Above-the-fold sections: synchronous curated transforms ──────────────
    legacy_essentials_builders = (
        ("summary", packet_sections.summary_block),
        ("key_takeaways", packet_sections.key_takeaways_block),
        ("top_things_to_know", packet_sections.top_things_to_know_block),
    ) if policy_version != "v1.3" else ()
    for section_id, builder in legacy_essentials_builders:
        result = builder(payload)
        if cfg.enable_v1_1_dedup:
            if claimed_dedup_keys and section_id in (
                "key_takeaways",
                "top_things_to_know",
            ):
                result["items"] = _suppress_body_dupes(result["items"])
            if section_id in ("summary", "key_takeaways", "top_things_to_know"):
                claimed_dedup_keys.update(
                    key for item in result["items"] if (key := item.get("_dedup_key"))
                )
        pipeline_status[section_id] = {
            "status": result["status"],
            "item_count": len(result["items"]),
            "duration_ms": result["duration_ms"],
        }
        if result["items"]:
            yield protocol.section_event(
                section_id,
                status="complete",
                items=result["items"],
                duration_ms=result["duration_ms"],
                **_section_meta(result),
            )

    # ── Parallel fan-out ─────────────────────────────────────────────────────
    retrieval_diagnostics: Dict[str, Any] = {}

    async def run_retrieval() -> Dict[str, Any]:
        refined_full: Dict[str, Any] = refined
        try:
            # Merge the (slow, parallel) LLM refinement into the registry-backed
            # scope before querying; degrade to the registry scope on failure.
            try:
                refined_full = enrich_refined_query(await refine_task, resolved, prompt)
            except Exception:
                refined_full = refined
            candidates = await _bounded_thread_call(
                retrieve_case_qas,
                refined_full,
                diagnostics=retrieval_diagnostics,
                policy_version=policy_version,
            )
            return {
                "pipeline_id": "pocket_pimped",
                "status": "complete" if candidates else "unavailable",
                "items": high_yield_items(candidates),
                "source_ids": [],
                "warnings": [],
                "duration_ms": retrieval_diagnostics.get("embedding_ms", 0)
                + retrieval_diagnostics.get("pinecone_query_ms", 0),
            }
        except Exception as exc:
            # Online retrieval is optional. The bundled, source-backed bank is
            # the deterministic outage path and must still return useful Q/A.
            try:
                from caseprep.services.rag_retrieval import bundled_semantic_qas, normalize_query, apply_v1_2_relevance_gate

                query = normalize_query(refined_full)
                candidates = bundled_semantic_qas(query, limit=15)
                if policy_version in {"v1.2", "v1.3"}:
                    candidates, _ = apply_v1_2_relevance_gate(
                        candidates, query, limit=15,
                        max_regional=2 if policy_version == "v1.3" else None,
                    )
                warnings.append(f"Online Pocket Pimped retrieval degraded: {type(exc).__name__}.")
                return {
                    "pipeline_id": "pocket_pimped",
                    "status": "complete" if candidates else "unavailable",
                    "items": high_yield_items(candidates),
                    "source_ids": [],
                    "warnings": [],
                    "duration_ms": 0,
                }
            except Exception as fallback_exc:
                return _failed_pipeline(
                    "pocket_pimped",
                    f"Pocket Pimped retrieval failed: {type(fallback_exc).__name__}",
                )

    async def run_enrichment(pimp_questions: List[Dict[str, Any]]) -> Optional[Any]:
        # A lean (certified / strongly-grounded) v1.2 packet still runs
        # enrichment, but only the themed gap-fill sections (decision_points /
        # postop) consume it — see ``lean_gap_fill_only`` below. Pimp pedagogy
        # and descriptive gap-fill stay grounded-only for those packets.
        if not (cfg.enable_v1_1_enrichment and openai_client and identity["canonical_slug"]):
            return None
        from caseprep.services.enrichment_v1_1 import enrich_packet_sections

        budget = (
            ENRICHMENT_TIMEOUT_SECONDS if payload else ENRICHMENT_GAP_FILL_TIMEOUT_SECONDS
        )
        try:
            return await asyncio.wait_for(
                asyncio.get_running_loop().run_in_executor(
                    None,
                    lambda: enrich_packet_sections(
                        identity["canonical_slug"],
                        payload,
                        identity=identity,
                        pimp_questions=pimp_questions,
                        openai_client=openai_client,
                        model=cfg.v1_1_model,
                    ),
                ),
                timeout=budget,
            )
        except asyncio.TimeoutError:
            # asyncio.TimeoutError stringifies to "", which produced the
            # useless warning "Enrichment degraded: ".
            warnings.append(f"Enrichment timed out after {budget:.0f}s.")
            return None
        except Exception as exc:
            warnings.append(f"Enrichment degraded: {type(exc).__name__}: {exc}")
            return None

    deterministic_pipelines = {
        "anatomy": packet_sections.important_anatomy_pipeline,
        "operative_flow": packet_sections.operative_flow_pipeline,
        "decision_points": packet_sections.decision_points_pipeline,
        "postop": packet_sections.postop_pipeline,
        "evidence": packet_sections.evidence_pipeline,
        "attending_questions": packet_sections.attending_questions_pipeline,
    }

    retrieval_task = asyncio.create_task(run_retrieval())
    yield protocol.progress_event(
        "retrieving", "Finding high-yield questions", 38, 65,
        elapsed_ms=int((time.monotonic() - started) * 1000),
    )
    section_tasks = {
        asyncio.create_task(_safe_pipeline(section_id, fn, payload)): section_id
        for section_id, fn in deterministic_pipelines.items()
    }

    # Enrichment-backed sections wait for the enrichment result; everything
    # else streams as soon as its pipeline completes. When no curated payload
    # exists, most sections are enrichment gap-fill targets too.
    # decision_points and postop no longer carry curated content (they used to
    # be keyword slices of pimp_questions); they are enrichment-only now.
    enrichment_sections = {"decision_points", "postop", "evidence"}
    if payload is None and cfg.enable_v1_1_enrichment:
        enrichment_sections |= {"anatomy", "operative_flow"}
    held_for_enrichment: Dict[str, Dict[str, Any]] = {}
    curated_questions: Optional[Dict[str, Any]] = None

    for task in asyncio.as_completed(list(section_tasks)):
        result = await task
        section_id = result.get("pipeline_id") or "unknown"
        pipeline_status[section_id] = {
            "status": result["status"],
            "item_count": len(result.get("items") or []),
            "duration_ms": result.get("duration_ms", 0),
        }
        for warning in result.get("warnings") or []:
            warnings.append(warning)
        if section_id == "attending_questions":
            curated_questions = result  # merged with retrieval below
            continue
        if section_id in enrichment_sections:
            held_for_enrichment[section_id] = result
            continue
        if result["status"] == "failed":
            yield protocol.section_error_event(section_id, (result.get("warnings") or ["failed"])[0])
        else:
            emit_items = _suppress_body_dupes(result.get("items") or [])
            if emit_items:
                yield protocol.section_event(
                    section_id,
                    status="complete",
                    items=emit_items,
                    duration_ms=result.get("duration_ms", 0),
                    **_section_meta({"items": emit_items}),
                )

    # ── Pimp questions: curated first, then Pocket Pimped RAG ────────────────
    while not retrieval_task.done():
        done, _ = await asyncio.wait({retrieval_task}, timeout=2.0)
        if done:
            break
        yield protocol.progress_event(
            "retrieving",
            "Searching grounded questions and teaching points",
            38,
            65,
            elapsed_ms=int((time.monotonic() - started) * 1000),
            heartbeat=True,
        )
    retrieval_result = await retrieval_task
    pipeline_status["pocket_pimped"] = {
        "status": retrieval_result["status"],
        "item_count": len(retrieval_result.get("items") or []),
        "duration_ms": retrieval_result.get("duration_ms", 0),
        "cache_hit": bool(retrieval_diagnostics.get("cache_hit")),
    }
    if retrieval_result["status"] == "failed":
        for warning in retrieval_result.get("warnings") or []:
            warnings.append(warning)

    curated_items = [
        *(approach_prep.get("questions") or []),
        *((curated_questions or {}).get("items") or []),
    ]
    pimp_items = _merge_pimp_questions(
        curated_items,
        retrieval_result.get("items") or [],
        prompt=prompt,
        prioritize_prompt=bool(identity.get("explicit_question")),
    )
    pimp_item_sources = {
        entry.get("source") for entry in pimp_items if entry.get("source")
    }
    pimp_source = (
        next(iter(pimp_item_sources))
        if len(pimp_item_sources) == 1
        else ("mixed" if pimp_item_sources else "rag")
    )

    def _pimp_event(items: List[Dict[str, Any]], status: str, generated_paths: List[str]) -> bytes:
        confidences = [entry.get("confidence") for entry in items if entry.get("confidence")]
        return protocol.section_event(
            "pimp_questions",
            status=status,
            items=items,
            source=pimp_source,
            confidence=round(min(confidences), 3) if confidences else None,
            generated_field_paths=generated_paths,
            duration_ms=retrieval_result.get("duration_ms", 0),
        )

    # Stream the merged questions immediately; pedagogy fields (pearl / why /
    # difficulty) arrive with a follow-up "complete" emission once enrichment
    # resolves. The client replaces the slot content in place.
    base_enrichment_enabled = bool(
        policy_version != "v1.3"
        and cfg.enable_v1_1_enrichment
        and openai_client
        and identity["canonical_slug"]
    )
    # A lean v1.2 packet (certified, or strongly grounded) keeps pimp questions
    # and descriptive sections grounded-only — no pedagogy pass, no padding.
    grounded_policy = policy_version in {"v1.2", "v1.3"}
    v1_2_lean = grounded_policy and (payload is not None or len(pimp_items) >= 8)
    pimp_enrichment_pending = base_enrichment_enabled and not v1_2_lean
    # decision_points / postop have no curated seed anymore, so even a lean
    # packet fills them from enrichment (clearly marked generated).
    enrichment_needed = base_enrichment_enabled
    lean_gap_fill_only = {"decision_points", "postop"}

    if pimp_items and pimp_enrichment_pending:
        yield _pimp_event(pimp_items, "partial", [])
    elif pimp_items:
        yield _pimp_event(pimp_items, "complete", [])
    elif retrieval_result["status"] == "failed":
        yield protocol.section_error_event("pimp_questions", "Pimp question retrieval failed.")

    enrichment = None
    if enrichment_needed:
        yield protocol.progress_event(
            "enhancing", "Enhancing the remaining case details", 65, 92,
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )
        enrichment_task = asyncio.create_task(run_enrichment(pimp_items))
        while not enrichment_task.done():
            done, _ = await asyncio.wait({enrichment_task}, timeout=2.0)
            if done:
                break
            yield protocol.progress_event(
                "enhancing",
                "Still building anatomy and operative details",
                65,
                92,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                heartbeat=True,
            )
        enrichment = await enrichment_task
    if pimp_enrichment_pending:
        generated_paths: List[str] = []
        if enrichment:
            pimp_items, generated_paths = enrichment.apply_to_pimp_questions(pimp_items)
        # Emit even when curated+RAG were empty — generated questions may be
        # the only pimp content for uncovered procedures (clearly marked).
        if pimp_items:
            yield _pimp_event(pimp_items, "complete", generated_paths)

    # ── Enrichment-backed sections (D/H/J + gap-fill) ────────────────────────
    ordered_enrichment_sections = (
        "anatomy",
        "operative_flow",
        "decision_points",
        "postop",
        "evidence",
    )
    for section_id in ordered_enrichment_sections:
        if section_id not in enrichment_sections:
            continue
        base = held_for_enrichment.get(section_id) or _failed_pipeline(section_id, "missing")
        items = list(base.get("items") or [])
        generated_paths = []
        # In lean mode only the themed gap-fill sections consume enrichment;
        # descriptive sections (anatomy / operative_flow) stay grounded-only.
        may_enrich = pimp_enrichment_pending or section_id in lean_gap_fill_only
        if enrichment and may_enrich:
            items, generated_paths = enrichment.apply_to_section(section_id, items)
        if section_id in ("anatomy", "operative_flow"):
            items = _suppress_body_dupes(items)
        if items:
            meta = _section_meta({"items": items})
            meta["generated_field_paths"] = generated_paths or meta["generated_field_paths"]
            yield protocol.section_event(
                section_id,
                status="complete",
                items=items,
                duration_ms=base.get("duration_ms", 0),
                **meta,
            )
            status_row = pipeline_status.setdefault(section_id, {"duration_ms": 0})
            status_row["item_count"] = len(items)
            status_row["status"] = "complete"
        elif base.get("status") == "failed":
            yield protocol.section_error_event(section_id, (base.get("warnings") or ["failed"])[0])

    # ── v1.3 focused Essentials synthesis ───────────────────────────────────
    if essentials_task is not None:
        try:
            essentials = await asyncio.wait_for(essentials_task, timeout=ESSENTIALS_TIMEOUT_SECONDS)
        except (asyncio.TimeoutError, Exception):
            essentials = None
        if essentials:
            pipeline_status["essentials"] = {
                "status": "complete",
                "item_count": 3,
                "duration_ms": essentials["duration_ms"],
                "fallback_reason": essentials.get("fallback_reason"),
            }
            if essentials.get("fallback"):
                warnings.append("Essentials contain evidence excerpts only; full brief unavailable.")
            yield protocol.section_event(
                "essentials",
                status="complete",
                payload=essentials["payload"],
                source=(
                    "grounded_fallback"
                    if essentials.get("fallback")
                    else (
                        "grounded_synthesis"
                        if (essentials.get("payload", {}).get("verification") or {}).get("passed")
                        else "ai_synthesis"
                    )
                ),
                confidence=essentials.get("confidence"),
                generated_field_paths=["payload"],
                duration_ms=essentials["duration_ms"],
            )
        else:
            pipeline_status["essentials"] = {
                "status": "failed",
                "item_count": 0,
                "duration_ms": 0,
            }
            warnings.append("Essentials synthesis was unavailable.")
            yield protocol.section_error_event(
                "essentials", "Essentials are temporarily unavailable."
            )

    # ── Sources + done ───────────────────────────────────────────────────────
    all_results = list(held_for_enrichment.values())
    if curated_questions:
        all_results.append(curated_questions)
    sources = collect_sources(retrieval_result.get("items") or [], all_results)
    if sources:
        yield protocol.section_event(
            "sources", status="complete", payload={"sources": sources}, source="mixed"
        )

    yield protocol.progress_event(
        "finalizing", "Finishing your case prep packet", 92, 99,
        elapsed_ms=int((time.monotonic() - started) * 1000),
    )
    yield protocol.done_event(
        pipeline_status,
        {
            "preflight_ms": preflight_ms,
            "retrieval_cache_hit": bool(retrieval_diagnostics.get("cache_hit")),
            "total_ms": int((time.monotonic() - started) * 1000),
        },
        list(dict.fromkeys(warnings)),
    )
