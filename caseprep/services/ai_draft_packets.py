"""AI-drafted packet content for procedures that have no certified payload.

Drafts live in ``data/caseprep/ai_drafts/<slug>.json`` (built offline by
``scripts/pilot_new_case``: Opus 5.5 from curated Orthobullets claims plus ROCK,
Miller's and Pocket Pimped excerpts, every line cited; standard-technique lines
cite "K"). They are not clinically reviewed, so everything served from them is
marked generated and the header carries an "AI draft — not reviewed" label.

The v1.3 stream uses a draft only to fill what live retrieval cannot: empty
clinical sections, the Essentials brief, and the front of the pimp-question list.
Set ``CASEPREP_AI_DRAFTS=0`` to turn it off without a deploy of new data.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from caseprep.pipelines.shared import item

DRAFT_DIR = Path(__file__).resolve().parents[2] / "data" / "caseprep" / "ai_drafts"
REVIEW_LABEL = "AI draft — not reviewed"
SOURCE_PREFIX = "aidraft"
STANDARD_TECHNIQUE_TITLE = "Standard technique (not source-backed; confirm with your attending)"

# Draft section -> (packet section, item label, item category). Order within a packet section follows this list.
SECTION_MAP = (
    ("indications", "decision_points", "Indication", "indication"),
    ("implants_and_fixation", "decision_points", "Implant or construct choice", "implant_choice"),
    ("pitfalls", "decision_points", "Pitfall", "pitfall"),
    ("setup_positioning", "operative_flow", "Setup", "setup"),
    ("approach", "operative_flow", "Approach", "exposure"),
    ("key_steps", "operative_flow", "Step", "critical_step"),
    ("checkpoints", "operative_flow", "Checkpoint", "checkpoint"),
    ("structures_at_risk", "anatomy", "Structure at risk", "structure_at_risk"),
    ("postop", "postop", "Post-op", "postop"),
)
FILLED_SECTIONS = ("decision_points", "operative_flow", "anatomy", "postop")
PIMP_LIMIT = 20


def enabled() -> bool:
    return os.getenv("CASEPREP_AI_DRAFTS", "1").strip().lower() not in {"0", "false", "off", "no"}


@lru_cache(maxsize=128)
def _load(slug: str) -> Optional[Dict[str, Any]]:
    if not slug or "/" in slug or "\\" in slug or slug.startswith("."):
        return None
    path = DRAFT_DIR / f"{slug}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("status") != "ai_draft" or data.get("slug") != slug:
        return None
    return data


def load_draft(slug: Optional[str]) -> Optional[Dict[str, Any]]:
    if not enabled() or not slug:
        return None
    return _load(slug)


def has_draft(slug: Optional[str]) -> bool:
    return load_draft(slug) is not None


def _source_ids(slug: str, citations: List[str]) -> List[str]:
    return [f"{SOURCE_PREFIX}:{slug}:{c}" for c in citations if c]


def _mark(entry: Optional[Dict[str, Any]], citations: List[str]) -> Optional[Dict[str, Any]]:
    if entry is None:
        return None
    entry.update({
        "generated": True,
        "source": "ai_draft",
        "provenance": "generated",
        "claim_support": "unsupported" if citations == ["K"] else "indirect",
        "procedure_relevance": "direct",
    })
    if citations == ["K"]:
        entry["supporting_detail"] = "Standard technique; not from a cited source."
    return entry


def draft_sections(draft: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    slug = draft["slug"]
    out: Dict[str, List[Dict[str, Any]]] = {section: [] for section in FILLED_SECTIONS}
    for key, section, label, category in SECTION_MAP:
        rows = (draft.get("sections") or {}).get(key) or []
        for index, row in enumerate(rows):
            question = f"{label} {index + 1}" if key == "key_steps" else label
            cites = list(row.get("citations") or [])
            entry = _mark(item(prefix=f"aidraft-{key}", question=question, answer=row.get("text"),
                               category=category, sources=_source_ids(slug, cites), confidence=0.7), cites)
            if entry:
                out[section].append(entry)
    return out


def draft_pimp_items(draft: Dict[str, Any]) -> List[Dict[str, Any]]:
    slug = draft["slug"]
    items = []
    for row in draft.get("pimp_questions") or []:
        cites = list(row.get("citations") or [])
        entry = _mark(item(prefix="aidraft-pimp", question=row.get("question"), answer=row.get("answer"),
                           category="attending_question", sources=_source_ids(slug, cites), confidence=0.7), cites)
        if entry:
            entry["procedure_relevance"] = "direct"
            items.append(entry)
    return items


def merge_pimp(draft: Dict[str, Any], live: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Draft questions first (written for this procedure), then live ones not already asked."""
    merged = draft_pimp_items(draft)
    seen = {entry["question"].strip().lower() for entry in merged}
    for entry in live:
        key = str(entry.get("question") or "").strip().lower()
        if key and key not in seen:
            seen.add(key)
            merged.append(entry)
    return merged[:PIMP_LIMIT]


def _texts(rows: List[Dict[str, Any]], limit: int) -> List[str]:
    return [str(r.get("text") or "").strip() for r in rows[:limit] if str(r.get("text") or "").strip()]


def draft_essentials(draft: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Essentials brief in the v1.3 payload shape, built from the draft. Never marked verified."""
    sections = draft.get("sections") or {}
    must = _texts(draft.get("must_know") or [], 8)
    indications = _texts(sections.get("indications") or [], 4)
    steps = _texts(sections.get("key_steps") or [], 6)
    pitfalls = _texts(sections.get("pitfalls") or [], 1)
    postop = _texts(sections.get("postop") or [], 4)
    if not (must or indications or steps):
        return None
    slug = draft["slug"]

    def cites(rows: List[Dict[str, Any]], limit: int) -> List[str]:
        return list(dict.fromkeys(s for r in rows[:limit] for s in _source_ids(slug, r.get("citations") or [])))

    payload = {
        "indications": {
            "summary": indications[0] if indications else "See the decision points below.",
            "key_points": indications[1:4],
            "case_specific_note": None,
        },
        "critical_portion": {
            "name": "Key operative steps",
            "summary": must[0] if must else (steps[0] if steps else ""),
            "why_it_matters": must[1] if len(must) > 1 else "See the must-know points below.",
            "execution_points": steps,
            "failure_mode": pitfalls[0] if pitfalls else "See the pitfalls under decision points.",
        },
        "postop_protocol": {
            "summary": postop[0] if postop else "Confirm the operating surgeon's postoperative protocol.",
            "immediate_priorities": postop[1:4],
            "immobilization": None,
            "weight_bearing": None,
            "motion": None,
            "follow_up": None,
            "red_flags": [],
            "variability_note": "AI draft, not clinically reviewed. Confirm the operating surgeon's protocol.",
        },
        "must_know": must,
        "citations": {
            "indications.summary": cites(sections.get("indications") or [], 1),
            "critical_portion.summary": cites(draft.get("must_know") or [], 1),
            "critical_portion.execution_points": cites(sections.get("key_steps") or [], 6),
            "postop_protocol.summary": cites(sections.get("postop") or [], 1),
        },
        "verification": {
            "passed": False,
            "errors": [f"{REVIEW_LABEL}: lines are cited but have not been checked by a reviewer."],
            "core_claim_coverage": 0.0,
            "cited_evidence_count": len({c for r in draft.get("must_know") or [] for c in r.get("citations") or []}),
            "source_ids": cites(draft.get("must_know") or [], 8),
            "confidence": 0.7,
            "ai_draft": True,
        },
    }
    return payload


def draft_sources(draft: Dict[str, Any]) -> List[Dict[str, Any]]:
    slug = draft["slug"]
    rows = [
        {"source_id": f"{SOURCE_PREFIX}:{slug}:{cid}", "url": src.get("url") or "", "title": src.get("title") or cid}
        for cid, src in sorted((draft.get("sources") or {}).items())
    ]
    rows.append({"source_id": f"{SOURCE_PREFIX}:{slug}:K", "url": "", "title": STANDARD_TECHNIQUE_TITLE})
    return rows
