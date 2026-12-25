"""On-demand case briefs for procedures the registry does not know.

A prompt the resolver cannot place (e.g. "below knee amputation") starts a
background build that runs the same pipeline as the curated briefs
(scripts/briefs/generate.py + grade.py):

  1. identify  (Haiku)  is it an orthopaedic operation; a known procedure in
                        other words; its name, aliases, Boards topics, book
                        queries and approach-library packets
  2. evidence           approach packets (A), Boards facts for the topics (F),
                        ROCK + Miller's passages by BM25 (B)
  3. write     (Opus)   generate.SYSTEM + SCHEMA, parse, lint
  4. review    (Opus)   grade, apply the grader's line fixes, regrade (up to
                        REPAIR_ROUNDS); served only if grade.status_from_grade
                        says "ai_brief" (no critical, no high-confidence major)

Results live outside the git checkout (CASEPREP_RUNTIME_DIR, default
~/caseprep-runtime/ondemand) so deploys keep them; case_briefs.load_brief/
load_board fall back to them. Every later prompt with a known alias is served
instantly. Spend is capped per UTC day (CASEPREP_ONDEMAND_DAILY_CAP_USD,
default 5.00); CASEPREP_ONDEMAND_BRIEFS=0 turns the feature off.
"""
from __future__ import annotations

import fcntl
import importlib.util
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from caseprep.services import ondemand_corpus as corpus

log = logging.getLogger("caseprep.ondemand")

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "briefs"
REVIEW_LABEL = "AI brief — built on demand, not reviewed"
HAIKU = "claude-haiku-5-5"
OPUS = "claude-opus-5-5"
PRICES = {OPUS: (4.00, 20.00), HAIKU: (0.10, 0.50)}
WRITE_EFFORT = "medium"
REPAIR_ROUNDS = 2
MAX_TOPICS = 5
STALE_BUILD_S = 20 * 60      # a build that has not finished by then is treated as dead
RETRY_FAILED_S = 7 * 24 * 3600
BOOK_CHARS = 1400

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ondemand-brief")
_inflight: set = set()
_inflight_lock = threading.Lock()


# ---------------------------------------------------------------- config + storage
def enabled() -> bool:
    on = os.getenv("CASEPREP_ONDEMAND_BRIEFS", "1").strip().lower() not in {"0", "false", "off", "no"}
    return on and bool(os.getenv("ANTHROPIC_API_KEY")) and corpus.available()


def daily_cap() -> float:
    try:
        return float(os.getenv("CASEPREP_ONDEMAND_DAILY_CAP_USD", "5.00"))
    except ValueError:
        return 5.00


def runtime_dir() -> Path:
    base = Path(os.getenv("CASEPREP_RUNTIME_DIR", "~/caseprep-runtime")).expanduser()
    return base / "ondemand"


def _dirs() -> Dict[str, Path]:
    root = runtime_dir()
    out = {"root": root, "briefs": root / "briefs", "boards": root / "boards", "work": root / "work"}
    for p in out.values():
        p.mkdir(parents=True, exist_ok=True)
    return out


@contextmanager
def _locked(name: str):
    path = _dirs()["root"] / f".{name}.lock"
    with open(path, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def prompt_key(prompt: str) -> str:
    words = re.findall(r"[a-z0-9]+", str(prompt or "").lower())
    drop = {"a", "an", "the", "for", "of", "in", "on", "with", "case", "prep", "prepare", "help", "me",
            "left", "right", "l", "r", "bilateral", "tomorrow", "today", "my", "i", "have", "doing", "using"}
    return " ".join(w for w in words if w not in drop)[:160]


def _index() -> Dict[str, Any]:
    return _read_json(_dirs()["root"] / "index.json", {"prompts": {}, "aliases": {}, "jobs": {}})


def _save_index(idx: Dict[str, Any]) -> None:
    _write_json(_dirs()["root"] / "index.json", idx)


def _safe_slug(slug: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9_]{3,80}", slug or ""))


def load_brief(slug: str) -> Optional[Dict[str, Any]]:
    if not _safe_slug(slug):
        return None
    data = _read_json(_dirs()["briefs"] / f"{slug}.json", None)
    return data if data and data.get("slug") == slug else None


def load_board(slug: str) -> Optional[Dict[str, Any]]:
    if not _safe_slug(slug):
        return None
    data = _read_json(_dirs()["boards"] / f"{slug}.json", None)
    return data if data and data.get("slug") == slug else None


def display_name(slug: str) -> Optional[str]:
    b = load_brief(slug)
    return ((b or {}).get("ondemand") or {}).get("display_name")


# ---------------------------------------------------------------- spend
def spent_today() -> float:
    day = time.strftime("%Y-%m-%d", time.gmtime())
    return float(_read_json(_dirs()["root"] / "spend.json", {}).get(day, {}).get("usd", 0.0))


def _cost(model: str, usage) -> float:
    pin, pout = PRICES[model]
    return (usage.input_tokens * pin + usage.output_tokens * pout) / 1e6


def _guard(upcoming: float) -> None:
    if spent_today() + upcoming > daily_cap():
        raise _Capped(f"daily cap ${daily_cap():.2f} reached")


def _record(model: str, usage, label: str) -> float:
    usd = _cost(model, usage)
    day = time.strftime("%Y-%m-%d", time.gmtime())
    with _locked("spend"):
        path = _dirs()["root"] / "spend.json"
        ledger = _read_json(path, {})
        entry = ledger.setdefault(day, {"usd": 0.0, "calls": []})
        entry["usd"] = round(entry["usd"] + usd, 5)
        entry["calls"].append({"at": time.strftime("%H:%M:%S", time.gmtime()), "label": label, "model": model,
                               "in": usage.input_tokens, "out": usage.output_tokens, "usd": round(usd, 5)})
        _write_json(path, ledger)
    return usd


class _Capped(RuntimeError):
    pass


# ---------------------------------------------------------------- offline pipeline modules
def _script(name: str):
    spec = importlib.util.spec_from_file_location(f"briefs_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


_mods: Dict[str, Any] = {}


def _gen():
    if "generate" not in _mods:
        _mods["generate"] = _script("generate")
    return _mods["generate"]


def _grade():
    if "grade" not in _mods:
        _mods["grade"] = _script("grade")
    return _mods["grade"]


def _client():
    import anthropic
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=2, timeout=600)


def _text(msg) -> str:
    if msg.stop_reason == "refusal":
        raise ValueError("refusal")
    if msg.stop_reason == "max_tokens":
        raise ValueError("hit max_tokens")
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


# ---------------------------------------------------------------- state lookups
def lookup(prompt: str) -> Optional[Dict[str, Any]]:
    """Where an unresolved prompt stands: ready / building / existing / rejected / failed / capped, or None."""
    if not enabled():
        return None
    key = prompt_key(prompt)
    if not key:
        return None
    idx = _index()
    slug = idx["aliases"].get(key)
    if slug and load_brief(slug):
        return {"state": "ready", "slug": slug, "name": display_name(slug) or slug.replace("_", " ")}
    job = idx["jobs"].get(idx["prompts"].get(key) or key)
    if not job:
        return None
    state = job.get("state")
    if state == "building" and time.time() - job.get("started", 0) > STALE_BUILD_S:
        return None
    if state in ("failed", "capped") and time.time() - job.get("finished", 0) > (
            RETRY_FAILED_S if state == "failed" else 3600):
        return None
    if state == "ready" and job.get("slug") and load_brief(job["slug"]):
        return {"state": "ready", "slug": job["slug"], "name": job.get("name") or job["slug"]}
    return {k: v for k, v in job.items() if k in ("state", "slug", "name", "reason", "existing_slug", "started")}


def ensure(prompt: str) -> Optional[Dict[str, Any]]:
    """lookup(), starting a background build when the prompt is new. None = feature off."""
    if not enabled():
        return None
    found = lookup(prompt)
    if found:
        return found
    key = prompt_key(prompt)
    if not key:
        return None
    if spent_today() + 0.5 > daily_cap():
        return {"state": "capped", "reason": "daily cap"}
    with _locked("index"):
        idx = _index()
        job = idx["jobs"].get(key)
        if job and job.get("state") == "building" and time.time() - job.get("started", 0) <= STALE_BUILD_S:
            return {"state": "building", "started": job["started"]}
        idx["prompts"][key] = key
        idx["jobs"][key] = {"state": "building", "prompt": prompt[:300], "started": time.time()}
        _save_index(idx)
    with _inflight_lock:
        if key in _inflight:
            return {"state": "building"}
        _inflight.add(key)
    _executor.submit(_run_job, key, prompt)
    return {"state": "building", "started": time.time()}


def _finish(key: str, **fields) -> None:
    with _locked("index"):
        idx = _index()
        job = idx["jobs"].setdefault(key, {})
        job.update(fields, finished=time.time())
        slug = fields.get("slug")
        if fields.get("state") == "ready" and slug:
            for alias in [key, *(fields.pop("aliases", None) or [])]:
                k = prompt_key(alias)
                if k:
                    idx["aliases"][k] = slug
            job.pop("aliases", None)
        _save_index(idx)


def _run_job(key: str, prompt: str) -> None:
    try:
        result = build(prompt)
        _finish(key, **result)
    except _Capped as exc:
        _finish(key, state="capped", reason=str(exc))
    except Exception as exc:  # noqa: BLE001 — a failed build must not take the worker down
        log.exception("on-demand brief failed for %r", prompt)
        _finish(key, state="failed", reason=f"{type(exc).__name__}: {exc}"[:300])
    finally:
        with _inflight_lock:
            _inflight.discard(key)


# ---------------------------------------------------------------- 1. identify
IDENTIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["new_procedure", "existing_procedure", "not_an_orthopaedic_operation"]},
        "existing_slug": {"type": "string"},
        "display_name": {"type": "string"},
        "slug": {"type": "string"},
        "aliases": {"type": "array", "items": {"type": "string"}},
        "population": {"type": "string", "enum": ["adult", "pediatric"]},
        "topics": {"type": "array", "items": {"type": "string"}},
        "search_queries": {"type": "array", "items": {"type": "string"}},
        "approach_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["kind", "existing_slug", "display_name", "slug", "aliases", "population", "topics",
                 "search_queries", "approach_ids"],
    "additionalProperties": False,
}


def identify(cli, prompt: str) -> Dict[str, Any]:
    from procedure_registry import ALL_SLUGS, _get_display_for_slug, region_conflict  # type: ignore
    known = "\n".join(f"{s} | {_get_display_for_slug(s) or s}" for s in sorted(ALL_SLUGS))
    topics = "\n".join(f"{t['key']} | {t['name']} | {t['domain']}" for t in corpus.topic_listing())
    approaches = "\n".join(f"{aid} | {p.get('name') or aid}" for aid, p in sorted(corpus.approach_catalog().items()))
    text = (
        f"A resident typed this into an orthopaedic case-prep tool: {prompt!r}\n\n"
        "kind: new_procedure if it names a real orthopaedic operation (or an orthopaedic diagnosis whose usual "
        "operation is clear) that is NOT in KNOWN; existing_procedure if it is a KNOWN procedure in other words "
        "(abbreviation, synonym, typo); not_an_orthopaedic_operation for anything else (non-surgical questions, "
        "other specialties, gibberish, unsafe requests).\n"
        "existing_slug: the KNOWN slug for existing_procedure, else empty.\n"
        "display_name: the operation's standard name in title case (e.g. 'Below-Knee Amputation'); slug: "
        "lowercase_snake_case of it, not a KNOWN slug. aliases: 4-8 lowercase ways a resident would type it "
        "(abbreviations included).\n"
        f"topics: 1-{MAX_TOPICS} TOPICS keys a resident needs, most important first: (a) the condition treated; "
        "(b) every associated injury component or instability the operation must assess or fix; (c) the named "
        "surgical approach(es). Never neighbouring conditions treated by a different operation, or general "
        "topics (DVT, tourniquet, classification systems).\n"
        "search_queries: 6 short keyword queries (4-10 words) to find textbook passages on indications, technique "
        "and approach, structures at risk and complications, fixation or construct, rehab, and classic exam facts.\n"
        "approach_ids: 0-3 APPROACHES ids that are the exposure actually used; none if nothing fits, never a "
        "merely nearby one.\n\n"
        f"KNOWN (slug | name):\n{known}\n\nTOPICS (key | name | domain):\n{topics}\n\n"
        f"APPROACHES (id | name):\n{approaches}"
    )
    _guard(0.03)
    msg = cli.messages.create(
        model=HAIKU, max_tokens=3000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": IDENTIFY_SCHEMA}},
        messages=[{"role": "user", "content": text}],
    )
    _record(HAIKU, msg.usage, f"identify:{prompt_key(prompt)}")
    out = json.loads(_text(msg))
    valid_topics = {t["key"] for t in corpus.topic_listing()}
    out["topics"] = [t for t in out.get("topics") or [] if t in valid_topics][:MAX_TOPICS]
    out["approach_ids"] = [a for a in out.get("approach_ids") or [] if a in corpus.approach_catalog()][:3]
    out["existing_slug"] = out.get("existing_slug") if out.get("existing_slug") in set(ALL_SLUGS) else ""
    if out["existing_slug"] and region_conflict(out["existing_slug"], prompt):
        # Same guard as the resolver: never offer a KNOWN procedure from another
        # body region ("Hand Tendon Transfer" for a peroneal transfer). The
        # display name was written for that wrong procedure too, so building a
        # brief under it is not safe either; build() reports the job as failed.
        out["existing_slug"] = ""
        out["kind"] = "region_conflict"
    slug = re.sub(r"[^a-z0-9]+", "_", str(out.get("slug") or out.get("display_name") or "").lower()).strip("_")[:60]
    out["slug"] = slug if slug not in set(ALL_SLUGS) else f"{slug}_ondemand"
    return out


# ---------------------------------------------------------------- 2. evidence
def build_evidence(ident: Dict[str, Any]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    gen = _gen()

    def add(prefix: str, text: str, kind: str, source: List[str], limit: int = 600) -> None:
        text = gen._clean(text)
        if len(text) < 12:
            return
        n = sum(1 for r in rows if r["id"].startswith(prefix)) + 1
        rows.append({"id": f"{prefix}{n}", "text": text[:limit], "kind": kind, "source": source})

    catalog = corpus.approach_catalog()
    for aid in ident["approach_ids"]:
        pkt = catalog[aid]
        name = pkt.get("name") or aid
        add("A", f"[{name}] corridor: {pkt.get('corridor')}", "approach:corridor", [name])
        for field in ("positioning", "incision", "superficial_interval", "deep_interval", "layers",
                      "structures_at_risk", "danger_zones", "exposure", "indications", "closure"):
            for it in (pkt.get(field) or [])[:2]:
                add("A", f"[{name}] {field.replace('_', ' ')}: {it.get('text') if isinstance(it, dict) else it}",
                    f"approach:{field}", [name])
    board = corpus.board_for(ident["slug"], ident["topics"])
    for fact in board["facts"]:
        add("F", f"{fact.get('statement')} (board fact, tested {fact.get('tested')}x, {fact.get('tier')})",
            "board_fact", [f"Board fact: {fact.get('label')}"])
    for p in corpus.book_passages(ident["search_queries"] or [ident["display_name"]]):
        add("B", p["text"], "book:" + ("rock" if p["src"] == "ROCK" else "millers"),
            [f"{p['src']}: {p['title']} {p['loc']}"], limit=BOOK_CHARS)
    return {"rows": rows, "board": board, "approaches": ident["approach_ids"]}


# ---------------------------------------------------------------- 3. write
ONDEMAND_NOTE = (
    "This procedure has no curated packet. Evidence kinds: A = approach-library packets, F = Orthobullets-tested "
    "board facts, B = textbook passages (ROCK chapters and Miller's Review). Treat B like D in the rules: F wins over "
    "B on a conflict, and a B passage about a different operation or population must not be used for this one. "
    "Adult patient unless the procedure itself is pediatric. Never write a placeholder such as 'not covered by the "
    "evidence': when the evidence is silent on a postop field, give the usual order for this operation from your own "
    "knowledge (cite K) and put the surgeon-dependent choice in ask_attending."
)


_BOOK_IDS = re.compile(r"\s*\((?:per |see )?[ABDF]\d{1,3}(?:\s*[,;/]\s*(?:per )?[ABDF]\d{1,3})*\)")


def _strip_book_ids(node: Any) -> Any:
    """case_briefs.clean_text strips leaked D/F ids; on-demand briefs also cite A and B lines."""
    if isinstance(node, str):
        return _BOOK_IDS.sub("", node)
    if isinstance(node, list):
        return [_strip_book_ids(v) for v in node]
    if isinstance(node, dict):
        return {k: (v if k == "cite" else _strip_book_ids(v)) for k, v in node.items()}
    return node


def write(cli, ident: Dict[str, Any], ev: Dict[str, Any]) -> Dict[str, Any]:
    gen = _gen()
    lines = "\n".join(f"{r['id']} [{r['kind']}] {r['text']}" for r in ev["rows"])
    user = (f"Procedure: {ident['display_name']} (slug {ident['slug']}, {ident['population']} patient).\n"
            f"{ONDEMAND_NOTE}\n"
            "Fill common with what every variant shares; variants override only what differs.\n"
            "Lengths (common): indication 1-3, setup 3-5, steps 5-9, decisions 3-6, danger 3-6, must_know 5-7, "
            "oral_questions 4-6. Per variant: critical_moments 2-3, approach_notes 0-3, decisions 0-3, danger 0-3, "
            "postop_notes 0-3.\n"
            "Reply with one JSON object only (no prose, no code fence) matching this JSON Schema:\n"
            f"{json.dumps(gen.SCHEMA)}\n\nEvidence:\n{lines}")
    tin = (len(gen.SYSTEM) + len(user)) / 3.5
    _guard((tin * PRICES[OPUS][0] + 16000 * PRICES[OPUS][1]) / 1e6)
    msg = cli.messages.create(
        model=OPUS, max_tokens=32000,
        system=[{"type": "text", "text": gen.SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_config={"effort": WRITE_EFFORT},
    )
    _record(OPUS, msg.usage, f"write:{ident['slug']}")
    data, warnings = gen.lint(gen.parse(_text(msg)))
    data = {**data, "common": _strip_book_ids(data["common"]), "variants": _strip_book_ids(data["variants"])}
    return {
        "format_version": 1, "slug": ident["slug"], "status": "needs_review",
        "prompt_version": gen.PROMPT_VERSION + "+ondemand", "model": OPUS,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "evidence_base": "ondemand",
        "approach_ids": ev["approaches"],
        "evidence": {r["id"]: {"text": r["text"], "kind": r["kind"], "source": r["source"]} for r in ev["rows"]},
        "lint": warnings, "evidence_dropped": 0, **data,
    }


# ---------------------------------------------------------------- 4. review
def grade_brief(cli, brief: Dict[str, Any], name: str) -> Dict[str, Any]:
    g = _grade()
    content = (f"Procedure: {name} (slug {brief['slug']}).\n"
               f"Brief written by {brief.get('model')} from {brief.get('evidence_base')} evidence.\n"
               f"The writer's own stated gaps: {json.dumps(brief.get('gaps') or [])}\n\n{g.render(brief)}")
    tin = (len(g.SYSTEM) + len(content)) / 3.5
    _guard((tin * PRICES[OPUS][0] + 9000 * PRICES[OPUS][1]) / 1e6)
    msg = cli.messages.create(
        model=g.MODEL, max_tokens=16000,
        system=[{"type": "text", "text": g.SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": content}],
        output_config={"effort": g.EFFORT, "format": {"type": "json_schema", "schema": g.SCHEMA}},
    )
    _record(g.MODEL, msg.usage, f"grade:{brief['slug']}")
    return json.loads(_text(msg))


def _fixable(g, result: Dict[str, Any]) -> bool:
    return result.get("verdict") == "rework" or any(
        i["severity"] in g.FIX_SEVERITIES and i["confidence"] in g.FIX_CONFIDENCE for i in result.get("issues") or [])


def review(cli, brief: Dict[str, Any], name: str) -> Dict[str, Any]:
    g, gen = _grade(), _gen()
    result = grade_brief(cli, brief, name)
    history = []
    for _ in range(REPAIR_ROUNDS):
        # Repair every fixable issue, not only the blocking ones: a medium-confidence major
        # (e.g. "WBC >50k is diagnostic") would otherwise be served unfixed.
        if not _fixable(g, result):
            break
        applied, skipped = g.apply_fixes(brief, result)
        history.append({"issues": len(result["issues"]), "applied": applied, "skipped": skipped})
        if not applied:
            break
        cleaned, _ = gen.lint({"common": brief["common"], "variants": brief["variants"]})
        brief["common"], brief["variants"] = cleaned["common"], cleaned["variants"]
        result = grade_brief(cli, brief, name)
    brief["status"] = g.status_from_grade(result)
    brief["review"] = {
        "rubric_version": g.RUBRIC_VERSION, "grader": g.MODEL, "verdict": result["verdict"],
        "open_issues": {s: sum(1 for i in result["issues"] if i["severity"] == s) for s in ("critical", "major", "minor")},
        "issues": result["issues"], "repair_rounds": history,
        "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    return brief


# ---------------------------------------------------------------- pipeline
def build(prompt: str, cli=None) -> Dict[str, Any]:
    """Run the whole pipeline for one prompt; returns the job fields for the index."""
    cli = cli or _client()
    started = time.time()
    ident = identify(cli, prompt)
    if ident["kind"] == "not_an_orthopaedic_operation":
        return {"state": "rejected", "reason": "not an orthopaedic operation"}
    if ident["kind"] == "region_conflict":
        return {"state": "failed", "reason": "identified procedure is from another body region"}
    if ident["kind"] == "existing_procedure" and ident["existing_slug"]:
        from procedure_registry import _get_display_for_slug  # type: ignore
        return {"state": "existing", "existing_slug": ident["existing_slug"],
                "name": _get_display_for_slug(ident["existing_slug"]) or ident["existing_slug"]}
    slug = ident["slug"]
    if not _safe_slug(slug):
        return {"state": "rejected", "reason": "no usable procedure name"}
    if load_brief(slug):  # another wording of a procedure already built on demand
        return {"state": "ready", "slug": slug, "name": ident["display_name"], "aliases": ident["aliases"]}
    with _locked(f"build-{slug}"):
        if load_brief(slug):
            return {"state": "ready", "slug": slug, "name": ident["display_name"], "aliases": ident["aliases"]}
        ev = build_evidence(ident)
        brief = write(cli, ident, ev)
        brief = review(cli, brief, ident["display_name"])
        brief["ondemand"] = {
            "prompt": prompt[:300], "display_name": ident["display_name"], "aliases": ident["aliases"],
            "population": ident["population"], "topics": ident["topics"], "search_queries": ident["search_queries"],
            "build_seconds": round(time.time() - started, 1),
        }
        d = _dirs()
        _write_json(d["work"] / f"{slug}.json", brief)  # every build kept for review, served or not
        if brief["status"] != "ai_brief":
            return {"state": "failed", "reason": "did not pass review", "slug": slug, "name": ident["display_name"]}
        _write_json(d["boards"] / f"{slug}.json", ev["board"])
        _write_json(d["briefs"] / f"{slug}.json", brief)
    log.info("on-demand brief %s built in %.0fs", slug, time.time() - started)
    return {"state": "ready", "slug": slug, "name": ident["display_name"], "aliases": ident["aliases"]}


def load_build(slug: str) -> Optional[Dict[str, Any]]:
    if not _safe_slug(slug):
        return None
    data = _read_json(_dirs()["work"] / f"{slug}.json", None)
    return data if data and data.get("slug") == slug else None


def list_builds() -> List[Dict[str, Any]]:
    """Every on-demand build (served or held back), for review and promotion into the repo."""
    out = []
    for p in sorted(_dirs()["work"].glob("*.json")):
        b = _read_json(p, {})
        out.append({"slug": b.get("slug"), "status": b.get("status"), "generated_at": b.get("generated_at"),
                    "name": (b.get("ondemand") or {}).get("display_name"),
                    "open_issues": (b.get("review") or {}).get("open_issues")})
    return out
