"""Grade generated CasePrep case briefs with an independent clinical reviewer model.

Offline; spends API money under its own hard cap. Each brief in
data/caseprep/briefs/generated/<slug>.json is rendered as readable text (with
the location path of every line) and reviewed as an attending + oral-board
examiner would review a night-before brief for a PGY-2. Output:
data/caseprep/briefs/grades/<slug>.json, then `--report` writes
docs/caseprep-brief-grades.md.

    python scripts/briefs/grade.py --slugs quadriceps_tendon_repair            # synchronous
    python scripts/briefs/grade.py --all --batch submit                        # 50% price
    python scripts/briefs/grade.py --batch collect
    python scripts/briefs/grade.py --report

Spend ledger: .briefs_work/grade_spend.json, cap GRADE_CAP_USD (default 8.00) across every run.
This is a triage pass for a human reviewer, not clinical sign-off.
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
BRIEFS = ROOT / "data" / "caseprep" / "briefs"
GENERATED = BRIEFS / "generated"
GRADES = BRIEFS / "grades"
WORK = ROOT / ".briefs_work"
LEDGER = WORK / "grade_spend.json"
CAP = float(os.getenv("GRADE_CAP_USD", "8.00"))
WEB_ENV = ROOT.parent / "snaportho-web" / ".env.local"
MODEL = "claude-opus-5-5"
PRICES = {"claude-opus-5-5": (4.00, 20.00)}
RUBRIC_VERSION = "grade-v2"  # v2: a fix replaces exactly the quoted words, so it can be applied mechanically
EFFORT = os.getenv("GRADE_EFFORT", "high")


# ---------------------------------------------------------------- spend ledger
def ledger_total() -> float:
    return json.loads(LEDGER.read_text())["usd"] if LEDGER.exists() else 0.0


def ledger_add(usage, label: str, discount: float = 1.0) -> float:
    pin, pout = (p * discount for p in PRICES[MODEL])
    tin = (usage.input_tokens or 0) + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * 1.25 \
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * 0.1
    usd = tin * pin / 1e6 + (usage.output_tokens or 0) * pout / 1e6
    WORK.mkdir(exist_ok=True)
    with open(WORK / "grade_spend.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"usd": 0.0, "calls": []}
        data["calls"].append({"label": label, "in": usage.input_tokens, "out": usage.output_tokens,
                              "usd": round(usd, 5), "at": int(time.time())})
        data["usd"] = round(data["usd"] + usd, 5)
        LEDGER.write_text(json.dumps(data, indent=1))
    return usd


def guard(upcoming: float):
    spent = ledger_total()
    if spent + upcoming > CAP:
        raise SystemExit(f"Budget stop: spent ${spent:.3f} + next ${upcoming:.3f} > cap ${CAP:.2f}")


def client():
    """Key order: GRADE_ENV_FILE's ANTHROPIC_API_KEY, else the SDK's own resolution
    (ANTHROPIC_API_KEY env var or an `ant auth login` profile), else snaportho-web/.env.local."""
    import anthropic
    env_file = Path(os.environ["GRADE_ENV_FILE"]) if os.getenv("GRADE_ENV_FILE") else None
    if env_file is None and (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_PROFILE")):
        return anthropic.Anthropic(max_retries=3)
    env_file = env_file or WEB_ENV
    key = None
    for line in env_file.read_text().splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise SystemExit(f"ANTHROPIC_API_KEY missing from {env_file}")
    return anthropic.Anthropic(api_key=key, max_retries=3)


# ---------------------------------------------------------------- render
def _k(cite) -> str:
    return " (K: writer's own knowledge, no evidence)" if cite and "K" in cite else ""


def render(brief: dict) -> str:
    out: list[str] = []
    c = brief["common"]

    def items(path, rows, fmt):
        for i, r in enumerate(rows or []):
            out.append(f"[{path}[{i}]] {fmt(r)}{_k(r.get('cite'))}")

    out.append("== COMMON (true for every variant) ==")
    out.append(f"[common.plan] {c.get('plan', '')}")
    items("common.indication", c.get("indication"), lambda r: r["text"])
    items("common.setup", c.get("setup"), lambda r: r["text"])
    ap = c.get("approach") or {}
    out.append(f"[common.approach.name] {ap.get('name', '')}")
    if ap.get("incision"):
        out.append(f"[common.approach.incision] {ap['incision'].get('text', '')}{_k(ap['incision'].get('cite'))}")
    items("common.approach.intervals", ap.get("intervals"), lambda r: r["text"])
    items("common.approach.exposure", ap.get("exposure"), lambda r: r["text"])
    items("common.steps", c.get("steps"), lambda r: f"{r['title']}: {r['text']}")
    items("common.decisions", c.get("decisions"), lambda r: f"{r['title']}: {r['text']}")
    items("common.danger", c.get("danger"), lambda r: f"{r['structure']} | when: {r['when']} | protect: {r['protect']}")
    po = c.get("postop") or {}
    for f in ("immobilization", "weight_bearing", "motion", "dvt", "follow_up"):
        out.append(f"[common.postop.{f}] {po.get(f, '')}")
    for f in ("red_flags", "ask_attending"):
        for i, s in enumerate(po.get(f) or []):
            out.append(f"[common.postop.{f}[{i}]] {s}")
    items("common.must_know", c.get("must_know"), lambda r: r["text"])
    items("common.oral_questions", c.get("oral_questions"), lambda r: f"Q: {r['q']} A: {r['a']}")

    for vi, v in enumerate(brief.get("variants") or []):
        p = f"variants[{vi}]"
        out.append(f"\n== VARIANT {vi}: {v.get('label')} ({'DEFAULT' if v.get('is_default') else 'alt'}) ==")
        out.append(f"[{p}.your_case] {v.get('your_case', '')}")
        out.append(f"[{p}.match_terms] {', '.join(v.get('match_terms') or [])}")
        out.append(f"[{p}.plan] {v.get('plan', '')}")
        if v.get("approach_name"):
            out.append(f"[{p}.approach_name] {v['approach_name']}")
        items(f"{p}.approach_notes", v.get("approach_notes"), lambda r: r["text"])
        items(f"{p}.critical_moments", v.get("critical_moments"),
              lambda r: f"STEP: {r['step']} | CHECK: {r['check']} | MISTAKE: {r['mistake']}")
        items(f"{p}.decisions", v.get("decisions"), lambda r: f"{r['title']}: {r['text']}")
        items(f"{p}.danger", v.get("danger"), lambda r: f"{r['structure']} | when: {r['when']} | protect: {r['protect']}")
        if v.get("weight_bearing"):
            out.append(f"[{p}.weight_bearing] {v['weight_bearing']}")
        items(f"{p}.postop_notes", v.get("postop_notes"), lambda r: r["text"])
    return "\n".join(out)


def procedure_name(slug: str) -> str:
    try:
        sys.path.insert(0, str(ROOT))
        from procedure_registry import _get_display_for_slug  # type: ignore
        name = _get_display_for_slug(slug)
        if name:
            return name
    except Exception:
        pass
    return slug.replace("_", " ")


# ---------------------------------------------------------------- prompt + schema
SYSTEM = """You are a senior orthopaedic attending and oral-board examiner reviewing an AI-written night-before case brief. A PGY-2 will read it tonight and scrub the case tomorrow. Your review decides which briefs a human surgeon must fix before residents see them.

Judge against current standard of care and board-level knowledge (Orthobullets, AAOS, OTA/AO, Campbell's, Hoppenfeld). You do not see the evidence the writer used, so judge the content on its merits. Lines marked "K" came from the writer's own knowledge with no evidence behind them; scrutinize them.

Report problems, not praise. Flag:
- Factual errors: wrong anatomy, interval, nerve course, landmark, classification, threshold, implant choice, sequence, weight-bearing or rehab that would be wrong for that case.
- Unsafe guidance: anything that, if a resident followed it, could hurt a patient, or a dangerous omission (a structure at real risk that is missing from danger, a missing must-do check).
- Wrong oral-board answers, or must_know facts that are false or outdated.
- Variant problems: content inside a variant that is not true for that variant, a default that is not the most common version, missing clinically distinct variants that change the operation, or match_terms that would route a typed case to the wrong variant.
- Important gaps a PGY-2 would be embarrassed by tomorrow.

Do not flag: style or length; typical values that are reasonable and labelled typical; surgeon-dependent choices already routed to ask_attending; reasonable alternative techniques; missing citations.

Severity:
- critical: could cause patient harm if followed, or is flatly wrong on a core fact of the case (wrong interval, wrong nerve location, wrong side, contraindicated step, unsafe weight bearing).
- major: wrong or misleading fact a resident could be pimped on, wrong variant content, or an important omission.
- minor: imprecise, vague, outdated or slightly off, but not misleading in a way that matters.

For each issue quote the exact words (25 words or fewer) and give the [location] shown in front of the line. The quote must come from one field: never include the STEP:/CHECK:/MISTAKE:/Q:/A: labels or span a " | " separator. The fix replaces exactly the quoted words and must read correctly in their place, in the brief's voice (30 words or fewer); it will be applied mechanically. For an omission, quote the last words of the line the addition belongs in and make the fix those words plus the addition. For a match term, quote the term and give the corrected term, or an empty fix to remove it. Confidence is how sure you are that it is wrong: high (textbook-clear), medium (most sources disagree with it), low (debatable).

Scores 1-5 (5 = an attending would hand this to a resident unchanged): accuracy, safety, completeness, variants, oral_board.
Verdict: ship (no critical or major issues), ship_after_fixes (fixable with the line edits you listed), rework (structural problems: wrong approach, wrong or missing variants, many errors). Summary: two sentences or fewer."""

ISSUE = {"type": "object", "properties": {
    "severity": {"type": "string", "enum": ["critical", "major", "minor"]},
    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    "location": {"type": "string"}, "quote": {"type": "string"},
    "problem": {"type": "string"}, "fix": {"type": "string"}},
    "required": ["severity", "confidence", "location", "quote", "problem", "fix"], "additionalProperties": False}
SCORES = {"type": "object", "properties": {k: {"type": "integer"} for k in
                                           ("accuracy", "safety", "completeness", "variants", "oral_board")},
          "required": ["accuracy", "safety", "completeness", "variants", "oral_board"], "additionalProperties": False}
SCHEMA = {"type": "object", "properties": {
    "verdict": {"type": "string", "enum": ["ship", "ship_after_fixes", "rework"]},
    "scores": SCORES,
    "issues": {"type": "array", "items": ISSUE},
    "missing_variants": {"type": "array", "items": {"type": "string"}},
    "summary": {"type": "string"}},
    "required": ["verdict", "scores", "issues", "missing_variants", "summary"], "additionalProperties": False}


def request_params(slug: str) -> dict:
    brief = json.loads((GENERATED / f"{slug}.json").read_text())
    msg = (f"Procedure: {procedure_name(slug)} (slug {slug}).\n"
           f"Brief written by {brief.get('model')} from {brief.get('evidence_base')} evidence.\n"
           f"The writer's own stated gaps: {json.dumps(brief.get('gaps') or [])}\n\n{render(brief)}")
    return {"model": MODEL, "max_tokens": 16000,
            "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": msg}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}}}


def est_cost(slug: str, discount: float = 1.0) -> float:
    p = request_params(slug)
    tin = (len(p["system"][0]["text"]) + len(p["messages"][0]["content"])) / 3.5
    pin, pout = PRICES[MODEL]
    return discount * (tin * pin + 9000 * pout) / 1e6


def save(slug: str, text: str, usage) -> Path:
    return save_data(slug, json.loads(text), f"{MODEL} (API, effort {EFFORT})",
                     {"in": usage.input_tokens, "out": usage.output_tokens})


def save_data(slug: str, data: dict, grader: str, usage) -> Path:
    brief = json.loads((GENERATED / f"{slug}.json").read_text())
    out = {"slug": slug, "rubric_version": RUBRIC_VERSION, "grader": grader,
           "brief_model": brief.get("model"), "evidence_base": brief.get("evidence_base"),
           "brief_generated_at": brief.get("generated_at"),
           "graded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "usage": usage, **data}
    GRADES.mkdir(parents=True, exist_ok=True)
    path = GRADES / f"{slug}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    return path


def _validate(value, schema: dict, path: str):
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            raise ValueError(f"{path}: expected object")
        extra = set(value) - set(schema["properties"])
        if extra:
            raise ValueError(f"{path}: unexpected keys {sorted(extra)}")
        for key in schema["required"]:
            if key not in value:
                raise ValueError(f"{path}.{key}: missing")
            _validate(value[key], schema["properties"][key], f"{path}.{key}")
    elif kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path}: expected array")
        for i, v in enumerate(value):
            _validate(v, schema["items"], f"{path}[{i}]")
    elif kind == "string":
        if not isinstance(value, str):
            raise ValueError(f"{path}: expected string")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{path}: {value!r} not in {schema['enum']}")
    elif kind == "integer" and (not isinstance(value, int) or not 1 <= value <= 5):
        raise ValueError(f"{path}: expected integer 1-5")


def _text(msg) -> str:
    if msg.stop_reason == "refusal":
        raise ValueError("refusal")
    if msg.stop_reason == "max_tokens":
        raise ValueError("hit max_tokens")
    return next(b.text for b in msg.content if b.type == "text")


def run_one(cli, slug: str) -> dict:
    guard(est_cost(slug))
    msg = cli.messages.create(**request_params(slug))
    usd = ledger_add(msg.usage, f"{RUBRIC_VERSION}:{slug}")
    path = save(slug, _text(msg), msg.usage)
    print(f"{slug}: graded ${usd:.3f} in={msg.usage.input_tokens} out={msg.usage.output_tokens}", flush=True)
    return json.loads(path.read_text())


# ---------------------------------------------------------------- gate + repair
FIX_SEVERITIES = {"critical", "major"}
FIX_CONFIDENCE = {"high", "medium"}
_LABEL = re.compile(r"^(?:STEP|CHECK|MISTAKE|Q|A|when|protect):\s*")


def status_from_grade(grade: dict) -> str:
    """Served ("ai_brief") only with no critical issue and no high-confidence major issue."""
    blocking = [i for i in grade.get("issues") or []
                if i["severity"] == "critical" or (i["severity"] == "major" and i["confidence"] == "high")]
    return "needs_review" if blocking or grade.get("verdict") == "rework" else "ai_brief"


def _resolve(brief: dict, location: str):
    """'variants[1].critical_moments[0]' -> (parent container, key) so the value can be replaced."""
    parts = re.findall(r"[A-Za-z_]+|\[\d+\]", location)
    parent, key = None, None
    cur = brief
    for part in parts:
        parent, key = cur, (int(part[1:-1]) if part.startswith("[") else part)
        cur = cur[key]
    return parent, key


def _swap(text: str, quote: str, fix: str):
    if quote in text:
        return text.replace(quote, fix, 1)
    squash = lambda t: re.sub(r"\s+", " ", t).strip()
    if squash(quote) in squash(text):
        return squash(text).replace(squash(quote), fix, 1)
    return None


def apply_fixes(brief: dict, grade: dict) -> tuple[list[dict], list[dict]]:
    """Apply each critical/major (high or medium confidence) fix in place. Returns (applied, skipped)."""
    applied, skipped = [], []
    for issue in grade.get("issues") or []:
        if issue["severity"] not in FIX_SEVERITIES or issue["confidence"] not in FIX_CONFIDENCE:
            continue
        quote, fix = _LABEL.sub("", issue["quote"].strip().strip('"')), _LABEL.sub("", issue["fix"].strip())
        record = {k: issue[k] for k in ("severity", "location", "quote", "fix")}
        try:
            parent, key = _resolve(brief, issue["location"])
        except (KeyError, IndexError, TypeError):
            skipped.append({**record, "why": "location not found"})
            continue
        node = parent[key]
        done = False
        if " | " in quote or not quote:
            pass
        elif isinstance(node, str):
            new = _swap(node, quote, fix)
            if new is not None:
                parent[key], done = new.strip(), True
        elif isinstance(node, list) and all(isinstance(v, str) for v in node):  # match_terms
            new = _swap(", ".join(node), quote, fix)
            if new is not None:
                parent[key], done = [t.strip() for t in new.split(",") if t.strip()], True
        elif isinstance(node, dict):
            if node.get("title") and quote.startswith(f"{node['title']}: "):
                quote = quote[len(node["title"]) + 2:]
            for field, val in node.items():
                if field != "cite" and isinstance(val, str):
                    new = _swap(val, quote, fix)
                    if new is not None:
                        node[field], done = new.strip(), True
                        break
        (applied if done else skipped).append(record if done else {**record, "why": "quote not found in one field"})
    return applied, skipped


def mark_reviewed(slug: str, by: str) -> Path:
    """A surgeon fixed (or checked) the brief by hand: serve it with a reviewed label."""
    path = GENERATED / f"{slug}.json"
    brief = json.loads(path.read_text())
    brief.update({"status": "human_reviewed", "reviewed_by": by,
                  "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    path.write_text(json.dumps(brief, indent=1, ensure_ascii=False) + "\n")
    return path


# ---------------------------------------------------------------- report
def id_leaks() -> dict[str, list[str]]:
    """Evidence ids (D12, F4) in visible text, outside cite arrays. A# is skipped: it collides with
    pulley names (A1-A4) and AO codes (31A2)."""
    import re
    out = {}
    for p in sorted(GENERATED.glob("*.json")):
        d = json.loads(p.read_text())
        body = re.sub(r'"cite": \[[^\]]*\]', "", json.dumps({k: d.get(k) for k in ("common", "variants")}))
        ids = sorted(set(re.findall(r"\b[DF]\d{1,3}\b", body)))
        if ids:
            out[p.stem] = ids
    return out


def report() -> Path:
    grades = [json.loads(p.read_text()) for p in sorted(GRADES.glob("*.json"))]
    order = {"rework": 0, "ship_after_fixes": 1, "ship": 2}
    sev = {"critical": 0, "major": 1, "minor": 2}
    count = lambda g, s: sum(1 for i in g["issues"] if i["severity"] == s)
    grades.sort(key=lambda g: (order[g["verdict"]], -count(g, "critical"), -count(g, "major"), g["slug"]))
    tally = {v: sum(1 for g in grades if g["verdict"] == v) for v in order}
    L = [f"# CasePrep brief grades ({RUBRIC_VERSION})", "",
         f"{len(grades)} briefs graded by {', '.join(sorted({g.get('grader', '') for g in grades}))}. Triage for a human reviewer, not clinical sign-off.", "",
         f"- rework: {tally['rework']}", f"- ship after fixes: {tally['ship_after_fixes']}", f"- ship: {tally['ship']}",
         f"- issues: {sum(count(g, 'critical') for g in grades)} critical, {sum(count(g, 'major') for g in grades)} major, "
         f"{sum(count(g, 'minor') for g in grades)} minor", "",
         "## By writer model and evidence base", "",
         "| Group | Briefs | Rework | Fixes | Ship | Critical | Major | Major per brief |", "|---|---|---|---|---|---|---|---|"]
    for key in ("brief_model", "evidence_base"):
        for val in sorted({g.get(key) for g in grades}):
            sub = [g for g in grades if g.get(key) == val]
            maj = sum(count(g, "major") for g in sub)
            L.append(f"| {key.split('_')[-1]}: {val} | {len(sub)} | "
                     + " | ".join(str(sum(1 for g in sub if g['verdict'] == v)) for v in order)
                     + f" | {sum(count(g, 'critical') for g in sub)} | {maj} | {maj / len(sub):.1f} |")
    leaks = id_leaks()
    L += ["", "## Evidence ids leaking into resident-visible text", "",
          f"{len(leaks)} briefs show raw evidence ids (D#/F#) outside citations:" if leaks else "None found.", ""]
    L += [f"- {slug}: {', '.join(ids)}" for slug, ids in leaks.items()]
    L += ["", "## All briefs", "",
         "| Brief | Verdict | Crit | Major | Minor | Acc | Safe | Compl | Var | Oral | Writer | Evidence |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for g in grades:
        s = g["scores"]
        L.append(f"| {g['slug']} | {g['verdict']} | {count(g, 'critical')} | {count(g, 'major')} | {count(g, 'minor')} | "
                 f"{s['accuracy']} | {s['safety']} | {s['completeness']} | {s['variants']} | {s['oral_board']} | "
                 f"{(g.get('brief_model') or '').replace('claude-', '')} | {g.get('evidence_base')} |")
    L += ["", "## Critical and major issues", ""]
    for g in grades:
        top = sorted([i for i in g["issues"] if i["severity"] != "minor"], key=lambda i: sev[i["severity"]])
        if not top and not g["missing_variants"]:
            continue
        L += [f"### {g['slug']} ({g['verdict']})", "", g["summary"], ""]
        for i in top:
            L.append(f"- **{i['severity']}** ({i['confidence']}) `{i['location']}`: \"{i['quote']}\" "
                     f"{i['problem']} **Fix:** {i['fix']}")
        if g["missing_variants"]:
            L.append(f"- Missing variants: {'; '.join(g['missing_variants'])}")
        L.append("")
    path = ROOT / "docs" / "caseprep-brief-grades.md"
    path.write_text("\n".join(L) + "\n")
    return path


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slugs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--skip-graded", action="store_true")
    ap.add_argument("--batch", choices=["submit", "collect"])
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--render-dir", help="write reviewer packets (rubric + rendered briefs) here and exit")
    ap.add_argument("--import-dir", help="validate and import <slug>.json grades written by another grader")
    ap.add_argument("--grader", default="claude-opus-5-5 (Claude Code subagent)")
    ap.add_argument("--mark-reviewed", metavar="SLUG", help="set a hand-fixed brief to human_reviewed (needs --by)")
    ap.add_argument("--by", help="reviewer name for --mark-reviewed")
    ap.add_argument("--apply-status", action="store_true",
                    help="set ai_brief/needs_review on generated briefs from their saved grades (dry run without --write)")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    if args.report:
        print(report())
        return
    if args.mark_reviewed:
        if not args.by:
            raise SystemExit("--mark-reviewed needs --by '<reviewer name>'")
        print(mark_reviewed(args.mark_reviewed, args.by))
        return
    if args.apply_status:
        for gp in sorted(GRADES.glob("*.json")):
            bp = GENERATED / gp.name
            if not bp.exists():
                continue
            brief, new = json.loads(bp.read_text()), status_from_grade(json.loads(gp.read_text()))
            if brief.get("status") == "human_reviewed" or brief.get("status") == new:
                continue
            print(f"{gp.stem}: {brief.get('status')} -> {new}")
            if args.write:
                brief["status"] = new
                bp.write_text(json.dumps(brief, indent=1, ensure_ascii=False) + "\n")
        print("written" if args.write else "dry run (add --write to save)")
        return
    if args.render_dir:
        # Reviewer packets for graders outside the API path (e.g. Claude Code subagents).
        out = Path(args.render_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "RUBRIC.md").write_text(SYSTEM + "\n\nOutput: one JSON object matching this JSON Schema:\n"
                                       + json.dumps(SCHEMA, indent=1) + "\n")
        for p in sorted(GENERATED.glob("*.json")):
            (out / f"{p.stem}.txt").write_text(request_params(p.stem)["messages"][0]["content"] + "\n")
        print(f"rendered {len(list(GENERATED.glob('*.json')))} briefs to {out}")
        return
    if args.import_dir:
        # Validate externally produced grades and save them with the same metadata as API grades.
        ok, bad = 0, []
        for p in sorted(Path(args.import_dir).glob("*.json")):
            try:
                data = json.loads(p.read_text())
                _validate(data, SCHEMA, "$")
                save_data(p.stem, data, args.grader, None)
                ok += 1
            except Exception as e:  # noqa: BLE001
                bad.append(f"{p.stem}: {e}")
        print(f"imported {ok}; rejected {len(bad)}")
        for b in bad:
            print("  " + b)
        return
    slugs = sorted(p.stem for p in GENERATED.glob("*.json")) if args.all else (args.slugs or [])
    if args.skip_graded:
        slugs = [s for s in slugs if not (GRADES / f"{s}.json").exists()]

    if args.estimate or args.batch == "submit":
        disc = 0.5 if args.batch else 1.0
        total = sum(est_cost(s, disc) for s in slugs)
        print(f"{len(slugs)} briefs on {MODEL}/{EFFORT}: est ${total:.3f}; spent ${ledger_total():.3f} of ${CAP:.2f}")
        if args.estimate:
            return

    cli = client()
    if args.batch == "submit":
        from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
        from anthropic.types.messages.batch_create_params import Request
        guard(sum(est_cost(s, 0.5) for s in slugs))
        batch = cli.messages.batches.create(requests=[
            Request(custom_id=s, params=MessageCreateParamsNonStreaming(**request_params(s))) for s in slugs])
        WORK.mkdir(exist_ok=True)
        (WORK / "grade_batch.json").write_text(json.dumps({"id": batch.id, "slugs": slugs, "effort": EFFORT}))
        print(f"submitted batch {batch.id} ({len(slugs)} requests)")
        return
    if args.batch == "collect":
        meta = json.loads((WORK / "grade_batch.json").read_text())
        b = cli.messages.batches.retrieve(meta["id"])
        if b.processing_status != "ended":
            raise SystemExit(f"batch {b.id}: {b.processing_status} {b.request_counts}")
        ok, bad = 0, []
        for res in cli.messages.batches.results(meta["id"]):
            if res.result.type != "succeeded":
                bad.append(f"{res.custom_id}: {res.result.type}")
                continue
            msg = res.result.message
            ledger_add(msg.usage, f"{RUBRIC_VERSION}:batch:{res.custom_id}", discount=0.5)
            try:
                save(res.custom_id, _text(msg), msg.usage)
                ok += 1
            except Exception as e:  # noqa: BLE001
                bad.append(f"{res.custom_id}: {e}")
        print(f"saved {ok}; failed {len(bad)} {bad}; spent ${ledger_total():.3f} of ${CAP:.2f}")
        return

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for fut in [pool.submit(run_one, cli, s) for s in slugs]:
            try:
                fut.result()
            except SystemExit:
                raise
            except Exception as e:  # noqa: BLE001
                print(f"failed: {e}", file=sys.stderr)
    print(f"spent ${ledger_total():.3f} of ${CAP:.2f}")


if __name__ == "__main__":
    main()
