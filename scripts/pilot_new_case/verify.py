"""Stage 3: Haiku 5.5 checks every drafted line against the excerpts it cites.

Unlike the live `verify_essentials` (which only checks that citation ids exist),
this reads the cited text and judges whether it actually supports the line.

    python -m scripts.pilot_new_case.verify [slug ...]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor

from scripts.pilot_new_case.common import CASES, HAIKU, Spend, client, run_dir, text_of, write

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["verdict", "problem"],
    "properties": {
        "verdict": {"type": "string", "enum": ["supported", "partially_supported", "unsupported", "contradicted"]},
        "problem": {"type": "string"},
    },
}

INSTRUCTIONS = """You check a line from a surgical prep packet against the source excerpts it cites.
Judge ONLY from the excerpts, not from your own knowledge.
- supported: every factual element of the line (numbers, structures, directions, sides, recommendations) is stated in or directly implied by the excerpts.
- partially_supported: the main point is in the excerpts but a detail (a number, a side, a qualifier, an extra structure) is not.
- unsupported: the excerpts do not state the line's main point.
- contradicted: the excerpts say something different or opposite.
In `problem`, name the exact unsupported or contradicted element in under 25 words; empty string if supported."""


def items_of(draft):
    for sec, rows in draft["sections"].items():
        for i, it in enumerate(rows):
            yield f"{sec}.{i}", it["text"], it["citations"]
    for i, q in enumerate(draft["pimp_questions"]):
        yield f"pimp.{i}", f"Q: {q['question']}\nA: {q['answer']}", q["citations"]


def check(cli, spend, slug, key, text, cites, evidence, effort="low"):
    if cites == ["K"]:  # v3 standard-technique line: no excerpt to check against, graded by hand
        return key, {"verdict": "standard_technique", "problem": ""}
    excerpts = "\n\n".join(f"[{c}] {evidence[c]['source']} — {evidence[c]['title']}\n{evidence[c]['text']}"
                           for c in cites if c in evidence)
    if not excerpts:
        return key, {"verdict": "unsupported", "problem": "no valid citation"}
    resp = cli.messages.create(
        model=HAIKU, max_tokens=4000, system=INSTRUCTIONS,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": f"Line:\n{text}\n\nCited excerpts:\n\n{excerpts}"}],
    )
    spend.add(HAIKU, resp.usage, f"verify:{slug}:{key}")
    return key, json.loads(text_of(resp))


def verify(cli, spend, slug):
    pack = json.loads((run_dir(slug) / "evidence.json").read_text())
    draft = json.loads((run_dir(slug) / "draft.json").read_text())
    evidence = {r["evidence_id"]: r for r in pack["evidence"]}
    rows = list(items_of(draft))
    spend.check(0.02 * len(rows) / 10)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(pool.map(lambda r: check(cli, spend, slug, *r, evidence), rows))
    write(run_dir(slug) / "verification.json", results)
    tally = {}
    for v in results.values():
        tally[v["verdict"]] = tally.get(v["verdict"], 0) + 1
    print(f"{slug}: {len(rows)} lines {tally}")


def recheck(cli, spend, slug):
    """Second pass at medium effort on lines the first pass did not call supported."""
    pack = json.loads((run_dir(slug) / "evidence.json").read_text())
    draft = json.loads((run_dir(slug) / "draft.json").read_text())
    first = json.loads((run_dir(slug) / "verification.json").read_text())
    evidence = {r["evidence_id"]: r for r in pack["evidence"]}
    rows = [r for r in items_of(draft) if first[r[0]]["verdict"] not in ("supported", "standard_technique")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        second = dict(pool.map(lambda r: check(cli, spend, slug, *r, evidence, effort="medium"), rows))
    final = {k: {**v, "first_pass": v["verdict"]} for k, v in first.items()}
    for k, v in second.items():
        final[k] = {**v, "first_pass": first[k]["verdict"]}
    write(run_dir(slug) / "verification.json", final)
    tally = {}
    for v in final.values():
        tally[v["verdict"]] = tally.get(v["verdict"], 0) + 1
    print(f"{slug}: rechecked {len(rows)} -> {tally}")


def main():
    cli, spend = client(), Spend()
    args = sys.argv[1:]
    second = "--recheck" in args
    for slug in [a for a in args if a != "--recheck"] or [c["slug"] for c in CASES]:
        (recheck if second else verify)(cli, spend, slug)
    print(f"spend so far ${spend.data['usd']:.3f}")


if __name__ == "__main__":
    main()
