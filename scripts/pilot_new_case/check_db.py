"""Stage 2b (v2): check the whole draft against the curated Orthobullets claims.

The per-line citation check (verify.py) only asks "does the cited excerpt say this?".
In the v1 pilot every clinically wrong line was a faithful copy of a book sentence used
out of context, so it passed that check. This stage asks a different question: does any
Orthobullets claim contradict the line, or was the line moved out of its source context?
Flags are advisory: in the v2 pilot this check caught no real error and dropped one correct
line, so it no longer deletes anything. Its flags go to revise.py as hints to verify.

    PILOT_VARIANT=v2 python -m scripts.pilot_new_case.check_db [slug ...]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor

from scripts.pilot_new_case.common import CASES, SONNET, Spend, client, run_dir, text_of, write
from scripts.pilot_new_case.verify import items_of

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["flags"],
    "properties": {"flags": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["key", "verdict", "o_ids", "reason"],
        "properties": {
            "key": {"type": "string"},
            "verdict": {"type": "string", "enum": ["contradicted", "out_of_context", "overstated"]},
            "o_ids": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string"},
        },
    }}},
}

INSTRUCTIONS = """You are an orthopaedic attending checking a resident prep packet against a curated Orthobullets claim database.
For each packet line, decide whether it is clinically wrong for an adult undergoing this operation.
Flag a line only when:
- contradicted: an Orthobullets claim (O group) states something different (wrong side, number, direction, comparison, recommendation).
- out_of_context: the line restates a finding outside its context (a comparison result presented as a general expectation, a statement about another bone, age group or procedure), so a resident repeating it would be wrong.
- overstated: the main point is right but an absolute or missing qualifier makes it misleading.
Do not flag lines that are merely absent from the database, phrased differently, or less detailed. Use your own clinical knowledge to judge out_of_context lines, but cite the O groups you relied on (o_ids may be empty only for out_of_context).
Return only flagged lines; an empty list is a valid answer. reason: under 30 words."""


def check(cli, spend, slug):
    d = run_dir(slug)
    pack = json.loads((d / "evidence.json").read_text())
    draft = json.loads((d / "draft.json").read_text())
    ob = "\n\n".join(f"[{r['evidence_id']}] {r['title']}\n{r['text']}"
                     for r in pack["evidence"] if r["evidence_id"].startswith("O"))
    lines = "\n".join(f"{k}: {t.replace(chr(10), ' ')}" for k, t, _ in items_of(draft))
    spend.check(0.25)
    resp = cli.messages.create(
        model=SONNET, max_tokens=16000, system=INSTRUCTIONS,
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": f"Operation: {pack['case']['prompt']}\n\n"
                   f"Orthobullets claim groups:\n\n{ob}\n\nPacket lines (key: text):\n{lines}"}],
    )
    spend.add(SONNET, resp.usage, f"check_db:{slug}")
    flags = json.loads(text_of(resp))["flags"]
    drop = set()  # advisory only (see module docstring)
    final = {"sections": {}, "pimp_questions": [], "gaps": draft["gaps"], "removed": []}
    for sec, rows in draft["sections"].items():
        final["sections"][sec] = [r for i, r in enumerate(rows) if f"{sec}.{i}" not in drop]
    final["pimp_questions"] = [q for i, q in enumerate(draft["pimp_questions"]) if f"pimp.{i}" not in drop]
    text = {k: t for k, t, _ in items_of(draft)}
    final["removed"] = [{**f, "line": text.get(f["key"], "")} for f in flags if f["key"] in drop]
    final["kept_with_note"] = [{**f, "line": text.get(f["key"], "")} for f in flags if f["key"] not in drop]
    write(d / "db_check.json", flags)
    write(d / "final.json", final)
    n = sum(len(v) for v in final["sections"].values()) + len(final["pimp_questions"])
    print(f"{slug}: {len(flags)} flags, dropped {len(drop)}, final {n} lines")


def main():
    cli, spend = client(), Spend()
    slugs = sys.argv[1:] or [c["slug"] for c in CASES]
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda s: check(cli, spend, s), slugs))
    print(f"spend so far ${spend.data['usd']:.3f}")


if __name__ == "__main__":
    main()
