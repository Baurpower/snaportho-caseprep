"""Generate CasePrep case briefs (offline; spends API money under a hard cap).

One brief per procedure, with 1-4 clinically meaningful variants (e.g. tibial
plateau: lateral split-depression / medial / bicondylar). Evidence is local:
the procedure's AI-draft lines or certified payload (D#), its approved
approach-library packets (A#) and its ranked Orthobullets-derived board facts
(F#). The model may add a few standard-technique lines cited "K" (setup,
approach, steps only). Output: data/caseprep/briefs/generated/<slug>.json.

Pipeline (brief-v2), each step aimed at a failure found in the 2026-12-10 grading
(docs/caseprep-brief-grades.md):
  1. Evidence: boilerplate and placeholder lines are dropped, structured payload
     items are flattened readably, and reviewer corrections in
     data/caseprep/briefs/evidence_overrides.json drop or replace bad lines.
  2. Writer: Opus by default (Haiku wrote every critical error in brief-v1), with
     rules for keeping anatomic direction exactly as the evidence states it.
  3. Lint: leaked evidence ids are stripped; K outside setup/approach/steps,
     uncited lines and match terms shared by two variants are recorded.
  4. Review: scripts/briefs/grade.py grades the brief, its line fixes are applied,
     and it is graded again. status is "ai_brief" (served) only when no critical
     or high-confidence major issue is left; otherwise "needs_review" (not served).

    python scripts/briefs/generate.py --slugs tibial_plateau_fracture_orif
    python scripts/briefs/generate.py --all --batch submit|collect, then --review-only --all
    python scripts/briefs/generate.py --slugs X --no-review     # write only (status needs_review)

Spend ledger: .briefs_work/spend.json, cap BRIEFS_CAP_USD (default 5.00) across every run.
The review pass spends under grade.py's own cap (GRADE_CAP_USD).
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "caseprep"
BRIEFS = DATA / "briefs"
GENERATED = BRIEFS / "generated"
WORK = ROOT / ".briefs_work"
LEDGER = WORK / "spend.json"
CAP = float(os.getenv("BRIEFS_CAP_USD", "5.00"))
WEB_ENV = ROOT.parent / "snaportho-web" / ".env.local"
PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}
PROMPT_VERSION = "brief-v2"
DEFAULT_MODEL = "claude-opus-5-5"
OVERRIDES = BRIEFS / "evidence_overrides.json"
# Payload lines that carry no clinical content; the writer cited them as if they did.
BOILERPLATE = {
    "essential palpable landmark from approach or reduction content.",
    "review linked modules and source urls",
    "memorize key sar and landmarks",
    "practice the 10+ pimp questions",
    "walk through the night-before checklist",
    "confirm any case-specific fluoroscopy or approach details",
}
SKIP_PAYLOAD_FIELDS = {"night_before_review_checklist"}

sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------- spend ledger
def ledger_total() -> float:
    return json.loads(LEDGER.read_text())["usd"] if LEDGER.exists() else 0.0


def ledger_add(model: str, usage, label: str, discount: float = 1.0) -> float:
    pin, pout = (p * discount for p in PRICES[model])
    tin = (usage.input_tokens or 0) + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * 1.25 \
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * 0.1
    usd = tin * pin / 1e6 + (usage.output_tokens or 0) * pout / 1e6
    WORK.mkdir(exist_ok=True)
    with open(WORK / "spend.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"usd": 0.0, "calls": []}
        data["calls"].append({"label": label, "model": model, "in": usage.input_tokens,
                              "out": usage.output_tokens, "usd": round(usd, 5), "at": int(time.time())})
        data["usd"] = round(data["usd"] + usd, 5)
        LEDGER.write_text(json.dumps(data, indent=1))
    return usd


def guard(upcoming: float):
    spent = ledger_total()
    if spent + upcoming > CAP:
        raise SystemExit(f"Budget stop: spent ${spent:.3f} + next ${upcoming:.3f} > cap ${CAP:.2f}")


def client():
    import anthropic
    key = None
    for line in WEB_ENV.read_text().splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY missing from snaportho-web/.env.local")
    return anthropic.Anthropic(api_key=key, max_retries=3)


# ---------------------------------------------------------------- evidence
def _clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _procedure_name(slug: str) -> str:
    from procedure_registry import _get_display_for_slug  # type: ignore
    try:
        return _get_display_for_slug(slug) or slug.replace("_", " ")
    except Exception:
        return slug.replace("_", " ")


def approach_ids_for(slug: str) -> list[str]:
    """Approved packets that apply to this procedure, minus ones built for another population/setting."""
    ids = []
    mappings = DATA.parent / "approach_library" / "procedure_mappings.jsonl"
    aliases = DATA.parent / "approach_library" / "procedure_id_aliases.jsonl"
    for path in (mappings, aliases):
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row.get("procedure_id") == slug and row.get("mapping_status") != "legacy_review_required":
                ids.append(row["approach_id"])
    authored = DATA.parent / "approach_library" / "authored"
    for f in sorted(authored.glob("*.json")):
        pkt = json.loads(f.read_text())
        apps = json.dumps(pkt.get("procedure_applications") or [])
        if f'"{slug}"' in apps:
            ids.append(pkt["approach_id"])
    keep = []
    for aid in dict.fromkeys(ids):
        if not (authored / f"{aid}.json").exists():
            continue
        low = aid.lower()
        if "pediatric" in low and not any(w in slug for w in ("pediatric", "scfe", "ddh", "perthes", "supracondylar")):
            continue
        if "periprosthetic" in low or low.startswith(("knee_pp_", "hip_pp")):
            if "periprosthetic" not in slug:
                continue
        if any(w in low for w in ("safe_zone", "pin_safe", "exfix")):
            continue
        keep.append(aid)
    return keep[:4]


def _flatten(it) -> str:
    """Payload items are strings or dicts (e.g. surgical_layers). Dicts used to be json.dumps'd and
    cut at 420 chars, so the writer saw half a JSON object."""
    if isinstance(it, str):
        return it
    if not isinstance(it, dict):
        return str(it)
    if it.get("text"):
        return it["text"]
    head = it.get("layer_name") or it.get("structure") or it.get("name") or ""
    rest = [f"{v}" if k in ("what_user_should_know", "description") else f"{k.replace('_', ' ')}: {v}"
            for k, v in it.items() if k not in ("layer_name", "structure", "name") and isinstance(v, str) and v.strip()]
    rest += [f"{k.replace('_', ' ')}: {', '.join(map(str, v))}" for k, v in it.items()
             if isinstance(v, list) and v and all(isinstance(x, str) for x in v)]
    return f"{head}: {'; '.join(rest)}" if head else "; ".join(rest)


def load_overrides(slug: str) -> dict:
    """Reviewer corrections to evidence, kept across regenerations. See evidence_overrides.json _doc."""
    if not OVERRIDES.exists():
        return {}
    return json.loads(OVERRIDES.read_text()).get(slug) or {}


def build_evidence(slug: str) -> dict:
    rows = []
    ov = load_overrides(slug)
    drops = [d.lower() for d in ov.get("drop") or []]
    replaces = [(r["match"].lower(), r["text"]) for r in ov.get("replace") or []]
    dropped: list[str] = []

    def add(prefix, text, kind, source=None):
        text = _clean(text)
        if len(text) < 12 or text.lower() in BOILERPLATE:
            return
        low = text.lower()
        if any(d in low for d in drops):
            dropped.append(text)
            return
        for match, new in replaces:
            if match in low:
                text, kind, source = _clean(new), f"{kind}+corrected", ["Reviewer correction"]
                break
        rows.append({"id": f"{prefix}{sum(1 for r in rows if r['id'].startswith(prefix)) + 1}",
                     "text": text[:600], "kind": kind, "source": source})

    draft_path = DATA / "ai_drafts" / f"{slug}.json"
    payload_path = DATA / "procedures" / slug / "certified_payload.json"
    base = "none"
    if draft_path.exists():
        base = "ai_draft"
        draft = json.loads(draft_path.read_text())
        sources = draft.get("sources") or {}
        for section, items in (draft.get("sections") or {}).items():
            for it in items:
                cites = [c for c in it.get("citations") or [] if c != "K"]
                src = [sources.get(c, {}).get("title") or c for c in cites][:2]
                add("D", it.get("text"), f"draft:{section}", src or ["standard technique"])
        for it in draft.get("must_know") or []:
            add("D", it.get("text"), "draft:must_know")
        for q in draft.get("pimp_questions") or []:
            add("D", f"Q: {q.get('question')} A: {q.get('answer')}", "draft:pimp")
    if payload_path.exists() and not ov.get("exclude_certified"):
        base = "certified" if base == "none" else base + "+certified"
        p = json.loads(payload_path.read_text())
        add("D", p.get("procedure_overview"), "certified:overview", ["reviewed CasePrep payload"])
        for field in ("must_know_anatomy", "surgical_approach_anatomy", "structures_at_risk", "key_landmarks",
                      "common_mistakes", "fluoroscopy_checkpoints", "surgical_layers", "danger_zones",
                      "night_before_review_checklist"):
            if field in SKIP_PAYLOAD_FIELDS:
                continue
            for it in p.get(field) or []:
                add("D", _flatten(it), f"certified:{field}", ["reviewed CasePrep payload"])
        for q in p.get("attending_pimp_questions") or []:
            if isinstance(q, dict):
                add("D", f"Q: {q.get('question')} A: {q.get('answer')}", "certified:pimp", ["reviewed CasePrep payload"])
    for aid in approach_ids_for(slug):
        pkt = json.loads((DATA.parent / "approach_library" / "authored" / f"{aid}.json").read_text())
        name = pkt.get("name") or aid
        add("A", f"[{name}] corridor: {pkt.get('corridor')}", "approach:corridor", [name])
        for field in ("positioning", "incision", "superficial_interval", "deep_interval", "layers",
                      "structures_at_risk", "danger_zones", "exposure", "indications", "closure"):
            for it in (pkt.get(field) or [])[:2]:
                add("A", f"[{name}] {field.replace('_', ' ')}: {it.get('text') if isinstance(it, dict) else it}",
                    f"approach:{field}", [name])
    board = json.loads((BRIEFS / "board" / f"{slug}.json").read_text())
    for fact in board.get("facts") or []:
        add("F", f"{fact.get('statement')} (board fact, tested {fact.get('tested')}x, {fact.get('tier')})",
            "board_fact", [f"Board fact: {fact.get('label')}"])
    for extra in ov.get("add") or []:
        add("R", extra["text"], "reviewer_added", ["Reviewer correction"])
    return {"slug": slug, "base": base, "approaches": approach_ids_for(slug), "rows": rows, "dropped": dropped}


# ---------------------------------------------------------------- prompt + schema
SYSTEM = """You are an orthopaedic attending writing the night-before case brief for a PGY-2 who will scrub this case tomorrow. Write what they need to walk into the OR ready: the plan, the room setup, the approach, the few moments that decide the case, what can be hurt, and the post-op orders. Not a textbook chapter.

Evidence rules:
- Use only the numbered evidence lines. Every item cites the ids it rests on (e.g. ["D12","F3"]). Evidence ids go only in cite arrays, never in text.
- "K" (your own standard technique) is allowed only in common.setup, common.approach and common.steps, for positioning, incision, intervals and step order. Never use "K" for numbers, indications, outcomes, complication rates, danger structures, critical moments, decisions or anything a resident could be pimped on. If the evidence does not cover something important, say so in gaps instead of filling it in.
- If evidence lines conflict, prefer F (board facts) over D, and D over A, unless the A line is the specific approach being described. If they conflict on a safety point (a nerve, vessel, interval or weight bearing), do not pick one: leave it out and name the conflict in gaps.
- Lines whose kind ends in "+corrected" or that come from "reviewer_added" are surgeon corrections; they win over any line they contradict.
- Adult patient unless the procedure itself is pediatric.

Fidelity rules (the most dangerous errors in earlier briefs broke these):
- Keep every spatial relation exactly as the evidence states it: medial/lateral, deep/superficial, proximal/distal, anterior/posterior, radial/ulnar. Do not swap which structure is the subject. "The cord lies lateral and deep to the bundle" means the bundle is medial and superficial to the cord.
- A line that describes a deformity or injury is not a step. To write the correction, reverse each direction the evidence gives (e.g. a flexed distal pole is corrected by extending it) and say which fragment moves which way.
- Keep qualified anatomic names whole: "ulnar aspect of the radial tuberosity" never becomes "ulnar tuberosity".
- Translation, rotation and release directions must match the deformity they correct (a valgus ankle needs lateral release and medial support; a bunion head moves lateral).
- Before writing each danger and critical moment, check it against the cited line word by word.

Variants:
- Define 1 to 4 variants: the clinically distinct versions of this case that change the approach, the critical steps or the post-op plan (e.g. tibial plateau: lateral split-depression (Schatzker I-III), medial plateau (Schatzker IV), bicondylar (Schatzker V-VI); ankle: isolated lateral malleolus vs bimalleolar vs trimalleolar with posterior malleolus fixation). Use one variant when the case does not meaningfully split.
- match_terms: lowercase words or short phrases a resident would type that point to this variant ("lateral", "schatzker ii", "split depression", "bicondylar").
- Exactly one variant has is_default true: the most common version.
- A match term must not appear in two variants, and must not be a word that the common version of the case also uses (e.g. a single-level term like "c3-4" belongs to the single-level variant, a bare "bennett" to the thumb).
- "common" holds only what is true for every variant. If positioning, approach, fixation or post-op differs between variants, leave it out of common and write it in each variant. Each variant adds only what is specific to it: plan (one sentence), approach_name (empty string if same as common), approach_notes, 2-3 critical_moments (always per variant), variant-only decisions and danger, weight_bearing (empty string if same as common) and postop_notes. Everything inside a variant must be true FOR THAT VARIANT.

Writing rules:
- One idea per line, 30 words or fewer, plain clinical English, no filler, no "per surgeon preference" except inside ask_attending.
- critical_moments are intraoperative actions (never indications or background). Each has: step (what you do), check (how you know it is right, e.g. the fluoro view or the finding), mistake (how it goes wrong and the consequence).
- postop fields are concrete orders with typical values (e.g. "Toe-touch weight bearing for 10-12 weeks"). Put true surgeon-dependent choices in ask_attending as a question the resident can ask ("TTWB 10 or 12 weeks?").
- decisions: titled lines (title = 2-5 words naming the decision, e.g. "Medial plate needed?").
- oral_questions: 4-6 questions an attending actually asks in the OR for this case, with crisp answers.
- must_know: the 5-7 facts you would be embarrassed not to know.
"""

ITEM = {"type": "object", "properties": {"text": {"type": "string"}, "cite": {"type": "array", "items": {"type": "string"}}},
        "required": ["text", "cite"], "additionalProperties": False}
TITLED = {"type": "object", "properties": {"title": {"type": "string"}, "text": {"type": "string"},
                                          "cite": {"type": "array", "items": {"type": "string"}}},
          "required": ["title", "text", "cite"], "additionalProperties": False}
DANGER = {"type": "object", "properties": {"structure": {"type": "string"}, "when": {"type": "string"},
                                          "protect": {"type": "string"}, "cite": {"type": "array", "items": {"type": "string"}}},
          "required": ["structure", "when", "protect", "cite"], "additionalProperties": False}
MOMENT = {"type": "object", "properties": {"step": {"type": "string"}, "check": {"type": "string"}, "mistake": {"type": "string"},
                                          "cite": {"type": "array", "items": {"type": "string"}}},
          "required": ["step", "check", "mistake", "cite"], "additionalProperties": False}
QA = {"type": "object", "properties": {"q": {"type": "string"}, "a": {"type": "string"},
                                      "cite": {"type": "array", "items": {"type": "string"}}},
      "required": ["q", "a", "cite"], "additionalProperties": False}
NSTR = {"anyOf": [{"type": "string"}, {"type": "null"}]}
APPROACH = {"type": "object", "properties": {
    "name": {"type": "string"}, "incision": ITEM, "intervals": {"type": "array", "items": ITEM},
    "exposure": {"type": "array", "items": ITEM}}, "required": ["name", "incision", "intervals", "exposure"],
    "additionalProperties": False}
POSTOP = {"type": "object", "properties": {
    "immobilization": {"type": "string"}, "weight_bearing": {"type": "string"}, "motion": {"type": "string"},
    "dvt": {"type": "string"}, "follow_up": {"type": "string"},
    "red_flags": {"type": "array", "items": {"type": "string"}},
    "ask_attending": {"type": "array", "items": {"type": "string"}},
    "cite": {"type": "array", "items": {"type": "string"}}},
    "required": ["immobilization", "weight_bearing", "motion", "dvt", "follow_up", "red_flags", "ask_attending", "cite"],
    "additionalProperties": False}


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


STRS = {"type": "array", "items": {"type": "string"}}
COMMON = _obj({
    "plan": {"type": "string"},
    "indication": {"type": "array", "items": ITEM},
    "setup": {"type": "array", "items": ITEM},
    "approach": APPROACH,
    "steps": {"type": "array", "items": TITLED},
    "decisions": {"type": "array", "items": TITLED},
    "danger": {"type": "array", "items": DANGER},
    "postop": POSTOP,
    "must_know": {"type": "array", "items": ITEM},
    "oral_questions": {"type": "array", "items": QA},
})
VARIANT = _obj({
    "id": {"type": "string"}, "label": {"type": "string"}, "your_case": {"type": "string"},
    "match_terms": STRS, "is_default": {"type": "boolean"},
    "plan": {"type": "string"},
    "approach_name": {"type": "string"},
    "approach_notes": {"type": "array", "items": ITEM},
    "critical_moments": {"type": "array", "items": MOMENT},
    "decisions": {"type": "array", "items": TITLED},
    "danger": {"type": "array", "items": DANGER},
    "weight_bearing": {"type": "string"},
    "postop_notes": {"type": "array", "items": ITEM},
})
SCHEMA = _obj({"common": COMMON, "variants": {"type": "array", "items": VARIANT}, "gaps": STRS})


def user_message(slug: str, ev: dict) -> str:
    lines = "\n".join(f"{r['id']} [{r['kind']}] {r['text']}" for r in ev["rows"])
    return (f"Procedure: {_procedure_name(slug)} (slug {slug}).\n"
            f"Fill common with what every variant shares; variants override only what differs.\n"
            f"Lengths (common): indication 1-3, setup 3-5, steps 5-9, decisions 3-6, danger 3-6, must_know 5-7, "
            f"oral_questions 4-6. Per variant: critical_moments 2-3, approach_notes 0-3, decisions 0-3, danger 0-3, postop_notes 0-3.\n"
            f"Reply with one JSON object only (no prose, no code fence) matching this JSON Schema:\n{json.dumps(SCHEMA)}\n\nEvidence:\n{lines}")


def request_params(slug: str, model: str, effort: str) -> dict:
    ev = build_evidence(slug)
    return {"model": model, "max_tokens": 32000,
            "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user_message(slug, ev)}],
            "output_config": {"effort": effort}}, ev


def est_cost(slug: str, model: str, discount: float = 1.0) -> float:
    _, ev = request_params(slug, model, "low")
    tin = 2500 + sum(len(r["text"]) for r in ev["rows"]) / 3.6
    pin, pout = PRICES[model]
    return discount * (tin * pin + 14000 * pout) / 1e6


def _check(value, schema: dict, path: str):
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            raise ValueError(f"{path}: expected object")
        for key in schema.get("required", []):
            if key not in value:
                raise ValueError(f"{path}.{key}: missing")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}")
    elif kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path}: expected array")
        for i, v in enumerate(value):
            _check(v, schema["items"], f"{path}[{i}]")
    elif kind == "string" and not isinstance(value, str):
        raise ValueError(f"{path}: expected string")
    elif kind == "boolean" and not isinstance(value, bool):
        raise ValueError(f"{path}: expected boolean")


def _coerce(value, schema: dict):
    """Fix small type slips (a list where a string belongs, a lone object where a list belongs)."""
    kind = schema.get("type")
    if kind == "string":
        if isinstance(value, dict):  # {"text": ..., "cite": [...]} where a plain string belongs
            value = value.get("text") or " ".join(str(v) for k, v in value.items() if k != "cite" and isinstance(v, str))
        if isinstance(value, list):
            return " ".join(str(v.get("text", v)) if isinstance(v, dict) else str(v) for v in value)
        if value is None:
            return ""
        return value if isinstance(value, str) else str(value)
    if kind == "array":
        if isinstance(value, (dict, str)):
            value = [value]
        if value is None:
            value = []
        return [_coerce(v, schema["items"]) for v in value] if isinstance(value, list) else value
    if kind == "object" and isinstance(value, dict):
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                value[key] = _coerce(value[key], sub)
            elif sub.get("type") in ("string", "array"):
                value[key] = "" if sub["type"] == "string" else []
    return value


def parse(text: str) -> dict:
    text = text.strip()
    data = _coerce(json.loads(text[text.index("{"): text.rindex("}") + 1]), SCHEMA)
    _check(data, SCHEMA, "$")
    if not data["variants"]:
        raise ValueError("no variants")
    return data


K_ALLOWED = ("common.setup", "common.approach", "common.steps")


def lint(data: dict) -> tuple[dict, list[str]]:
    """Deterministic checks after parsing. Strips leaked evidence ids; records K outside its fields,
    uncited lines and match terms shared by two variants (these get a human look)."""
    from caseprep.services.case_briefs import clean_text
    warnings: list[str] = []
    stripped = 0

    def walk(node, path):
        nonlocal stripped
        if isinstance(node, str):
            new = clean_text(node)
            stripped += new != node
            if re.search(r"\b[DF]\d{1,3}\b", new):
                warnings.append(f"{path}: evidence id left in text")
            return new
        if isinstance(node, list):
            return [walk(v, f"{path}[{i}]") for i, v in enumerate(node)]
        if isinstance(node, dict):
            cite = node.get("cite")
            if isinstance(cite, list):
                if not cite:
                    warnings.append(f"{path}: no citation")
                elif "K" in cite and not path.startswith(K_ALLOWED):
                    warnings.append(f"{path}: K (writer's own knowledge) outside setup/approach/steps")
            return {k: (v if k == "cite" else walk(v, f"{path}.{k}" if path else k)) for k, v in node.items()}
        return node

    data = {**data, "common": walk(data["common"], "common"), "variants": walk(data["variants"], "variants")}
    if stripped:
        warnings.append(f"stripped evidence ids from {stripped} lines")
    seen: dict[str, str] = {}
    for v in data["variants"]:
        for term in v.get("match_terms") or []:
            t = term.strip().lower()
            if t in seen and seen[t] != v["id"]:
                warnings.append(f"match term '{t}' is in variants {seen[t]} and {v['id']}")
            seen.setdefault(t, v["id"])
    return data, warnings


def save(slug: str, model: str, ev: dict, text: str, usage) -> Path:
    data, warnings = lint(parse(text))
    # Not served until the review pass sets ai_brief (or a surgeon sets human_reviewed).
    out = {"format_version": 1, "slug": slug, "status": "needs_review", "prompt_version": PROMPT_VERSION,
           "model": model, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "evidence_base": ev["base"], "approach_ids": ev["approaches"],
           "evidence": {r["id"]: {"text": r["text"], "kind": r["kind"], "source": r["source"]} for r in ev["rows"]},
           "lint": warnings, "evidence_dropped": len(ev.get("dropped") or []),
           **data}
    GENERATED.mkdir(parents=True, exist_ok=True)
    path = GENERATED / f"{slug}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return path


def review(slug: str, rounds: int = 1) -> str:
    """Grade the saved brief, apply the grader's line fixes, grade again; set status from the last grade.
    Spends under grade.py's own cap. Returns the new status."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import grade  # noqa: E402  (sibling script)
    cli = grade.client()
    path = GENERATED / f"{slug}.json"
    history = []
    result = grade.run_one(cli, slug)
    for _ in range(rounds):
        if grade.status_from_grade(result) == "ai_brief":
            break
        brief = json.loads(path.read_text())
        applied, skipped = grade.apply_fixes(brief, result)
        history.append({"issues": len(result["issues"]), "applied": applied, "skipped": skipped})
        if not applied:
            break
        cleaned, _ = lint({"common": brief["common"], "variants": brief["variants"]})
        brief["common"], brief["variants"] = cleaned["common"], cleaned["variants"]
        path.write_text(json.dumps(brief, indent=1, ensure_ascii=False) + "\n")
        result = grade.run_one(cli, slug)
    brief = json.loads(path.read_text())
    brief["status"] = grade.status_from_grade(result)
    brief["review"] = {
        "rubric_version": grade.RUBRIC_VERSION, "grader": grade.MODEL, "verdict": result["verdict"],
        "open_issues": {s: sum(1 for i in result["issues"] if i["severity"] == s) for s in ("critical", "major", "minor")},
        "repair_rounds": history, "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    path.write_text(json.dumps(brief, indent=1, ensure_ascii=False) + "\n")
    print(f"{slug}: {brief['status']} ({result['verdict']}; open {brief['review']['open_issues']})", flush=True)
    return brief["status"]


def run_one(cli, slug: str, model: str, effort: str, out_dir: Path | None = None):
    guard(est_cost(slug, model))
    params, ev = request_params(slug, model, effort)
    with cli.messages.stream(**params) as stream:
        msg = stream.get_final_message()
    usd = ledger_add(model, msg.usage, f"{PROMPT_VERSION}:{slug}")
    text = next(b.text for b in msg.content if b.type == "text")
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"{slug}: stop_reason {msg.stop_reason}")
    path = save(slug, model, ev, text, msg.usage)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / path.name).write_text(path.read_text())
    return slug, usd, msg.usage.input_tokens, msg.usage.output_tokens


def all_slugs() -> list[str]:
    return sorted(k for k in json.loads((BRIEFS / "topic_map.json").read_text()) if not k.startswith("_"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slugs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--out", help="also copy results to this dir (for side-by-side pilots)")
    ap.add_argument("--batch", choices=["submit", "collect"])
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-review", action="store_true", help="skip the grade-and-repair pass (brief stays needs_review)")
    ap.add_argument("--review-only", action="store_true", help="run the review pass on existing briefs (after a batch)")
    ap.add_argument("--repair-rounds", type=int, default=1)
    args = ap.parse_args()
    slugs = all_slugs() if args.all else (args.slugs or [])
    if args.skip_existing:
        slugs = [s for s in slugs if not (GENERATED / f"{s}.json").exists()]
    if args.review_only:
        for s in slugs:
            try:
                review(s, args.repair_rounds)
            except SystemExit:
                raise
            except Exception as exc:  # noqa: BLE001 - keep reviewing the others
                print(f"{s}: review failed: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        return
    if args.estimate:
        total = sum(est_cost(s, args.model, 0.5 if args.batch else 1.0) for s in slugs)
        print(f"{len(slugs)} briefs on {args.model}: est ${total:.3f}; spent so far ${ledger_total():.3f} of ${CAP:.2f}")
        return
    cli = client()
    if args.batch == "submit":
        from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
        from anthropic.types.messages.batch_create_params import Request
        est = sum(est_cost(s, args.model, 0.5) for s in slugs)
        guard(est)
        reqs = []
        for s in slugs:
            params, _ = request_params(s, args.model, args.effort)
            reqs.append(Request(custom_id=s, params=MessageCreateParamsNonStreaming(**params)))
        batch = cli.messages.batches.create(requests=reqs)
        WORK.mkdir(exist_ok=True)
        (WORK / "batch.json").write_text(json.dumps({"id": batch.id, "model": args.model, "slugs": slugs, "est": est}))
        print("submitted", batch.id, len(slugs), f"est ${est:.3f}")
        return
    if args.batch == "collect":
        meta = json.loads((WORK / "batch.json").read_text())
        status = cli.messages.batches.retrieve(meta["id"])
        print("status", status.processing_status, status.request_counts)
        if status.processing_status != "ended":
            return
        ok = bad = 0
        for res in cli.messages.batches.results(meta["id"]):
            if res.result.type != "succeeded":
                bad += 1
                print("FAILED", res.custom_id, res.result.type)
                continue
            msg = res.result.message
            label = f"{PROMPT_VERSION}:batch:{meta['id']}:{res.custom_id}"
            logged = {c["label"] for c in json.loads(LEDGER.read_text())["calls"]} if LEDGER.exists() else set()
            if label not in logged and f"{PROMPT_VERSION}:batch:{res.custom_id}" not in logged:
                ledger_add(meta["model"], msg.usage, label, discount=0.5)
            text = next((b.text for b in msg.content if b.type == "text"), "")
            if msg.stop_reason != "end_turn" or not text:
                bad += 1
                print("BAD", res.custom_id, msg.stop_reason)
                continue
            _, ev = request_params(res.custom_id, meta["model"], args.effort)
            try:
                save(res.custom_id, meta["model"], ev, text, msg.usage)
            except Exception as exc:  # noqa: BLE001 - keep the other results
                bad += 1
                print("UNPARSEABLE", res.custom_id, type(exc).__name__, str(exc)[:120])
                continue
            ok += 1
        print(f"saved {ok}, failed {bad}; spent ${ledger_total():.3f} of ${CAP:.2f}")
        print("Briefs are saved as needs_review. Run --review-only with the same slugs to grade, repair and gate them.")
        return
    out_dir = Path(args.out) if args.out else None

    def attempt(slug):
        for tries in (1, 2):
            try:
                result = run_one(cli, slug, args.model, args.effort, out_dir)
            except SystemExit:
                raise
            except Exception as exc:  # noqa: BLE001 - log, retry once, keep the run going
                print(f"{slug}: attempt {tries} failed: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
                continue
            if not args.no_review:
                try:  # a failed review leaves the brief at needs_review; never regenerate (and re-pay) for it
                    review(slug, args.repair_rounds)
                except SystemExit:
                    raise
                except Exception as exc:  # noqa: BLE001
                    print(f"{slug}: review failed, left at needs_review: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            return result
        return slug, 0.0, 0, 0

    with ThreadPoolExecutor(args.workers) as pool:
        for slug, usd, tin, tout in pool.map(attempt, slugs):
            print(f"{slug}: ${usd:.4f} in={tin} out={tout}", flush=True)
    print(f"spent ${ledger_total():.3f} of ${CAP:.2f}")


if __name__ == "__main__":
    main()
