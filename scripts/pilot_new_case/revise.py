"""Stage 3 (v3): senior-editor revision pass over a v2 draft.

What the v2 grading showed, and what this pass targets:
- Minor issues were mostly dropped hedges ("generally" -> "contraindicated", "suggests" -> "means"),
  facts moved out of context (manual-labour return-to-work given to everyone), internal contradictions
  (two weight-bearing timelines, overlapping gap thresholds), steps out of order, and gaps the
  evidence actually covered.
- 4-6 must-know Orthobullets groups per case were still uncited.
- The one wrong line came from a database claim itself, so the editor may reject a claim and must
  report it (suspect_claims) for the claim-review queue.
- The biggest remaining hole is practical technique (positioning, incision, repair steps, routine
  post-op) that none of the sources contain. The editor may fill those from standard teaching, but
  every such line is cited "K" so the reader and the grader can see it is not source-backed.

Input: pilot_out/<slug>/v2/{evidence,draft,db_check}.json. Output: pilot_out/<slug>/v3/.

    PILOT_VARIANT=v3 python -m scripts.pilot_new_case.revise [slug ...]
"""
from __future__ import annotations

import json
import sys
import time

from scripts.pilot_new_case.common import CASES, OPUS, OUT, Spend, client, run_dir, text_of, write
from scripts.pilot_new_case.generate import SECTIONS, render_pack, schema
from scripts.pilot_new_case.verify import items_of

K = "K"
K_SECTIONS = {"setup_positioning", "approach", "key_steps", "checkpoints", "postop", "structures_at_risk"}

SYSTEM = """You are the senior editor of CasePrep packets: what an orthopaedic resident reads the night before a case.
You receive the evidence pack (O = curated Orthobullets claim groups, primary; R = ROCK, M = Miller's, Q = Pocket Pimped, secondary; A = AO approach paraphrases, unreviewed), the current draft with line keys, advisory flags from an automated checker, the O groups the draft never cites, and the draft's gaps. Return the complete final packet.

Edit for these failure modes, which graders found in earlier drafts:
1. Hedges: keep the source's qualifiers (generally, usually, may, suggests, in selected patients). Never turn a relative statement into an absolute one.
2. Context: use each fact in its source's context: population (adult vs child, diabetic vs neuropathic), procedure, comparison arm, job type, fracture pattern. A comparison result is not a general expectation.
3. Consistency: every threshold, algorithm and timeline appears once in one consistent form; sections and pimp answers must agree. Resolve conflicts in favour of the O groups.
4. Order: key_steps follow the real operative sequence (e.g., guide pin before reaming).
5. Coverage: add every uncited O group that bears on doing this operation or on what an attending would ask (anatomy at risk, setup, approach, reduction or repair targets, intraoperative tests, implant choice, complications, rehab). Check each gap against the evidence; if the evidence covers it, fill it and drop the gap.
6. Suspect claims: if an O claim is wrong, misattributed or overstated against mainstream teaching (for example an evidence level the trials do not support), do not use it and report it as a `gaps` entry of the form "SUSPECT O<n>: <claim, shortened> -- <reason>".
7. Standard technique: for what the evidence cannot supply in setup_positioning, approach, key_steps, checkpoints, structures_at_risk and postop (positioning and padding, tourniquet, anesthesia or block, incision and landmarks, interval, the repair or fixation steps, closure, splint and routine post-op schedule), you may write standard, widely taught technique from your own knowledge and cite exactly ["K"]. Rules for K lines: only what most attendings would agree on; say "per surgeon preference" or give a range where practice varies; no study statistics, evidence levels, eponyms or numbers you are not sure of; never contradict an excerpt; at most 15 K lines. Do not use K for indications, outcomes, complication rates or pimp answers.

8. Organization: the packet stays at resident level, so it must be easy to scan. Within each section put the most important bullets first (key_steps in operative order), keep related bullets next to each other, and state each fact in one section only (pimp questions may test facts from the sections). Merge near-duplicates. Then write `must_know`: the 6-8 points an attending would most expect the resident to know for this case, each one sentence citing evidence (no K).

Everything else: keep correct lines as they are, keep 10-15 pimp questions, one fact per bullet under ~35 words, cite 1-3 evidence ids (an O id first when one covers the point), and leave in `gaps` only what remains uncovered."""


def _plain_citations(node):
    """Swap the citation enums for plain strings: with ~250 evidence ids repeated across 11 lists the
    enum grammar is too large to compile. Ids are validated after the response instead."""
    if isinstance(node, dict):
        if node.get("type") == "string" and "enum" in node:
            node.pop("enum")
        for v in node.values():
            _plain_citations(v)
    elif isinstance(node, list):
        for v in node:
            _plain_citations(v)
    return node


def revise_schema(ids):
    base = _plain_citations(json.loads(json.dumps(schema(ids + [K]))))
    # The API's grammar limit allows only one extra list on top of the v2 shape, so suspect claims
    # come back as prefixed `gaps` entries and are split out below.
    base["required"] = base["required"] + ["must_know"]
    base["properties"]["must_know"] = {"type": "array", "items": base["properties"]["sections"]["properties"]["indications"]["items"]}
    return base


def build_prompt(slug):
    src = OUT / slug / "v2"
    pack = json.loads((src / "evidence.json").read_text())
    draft = json.loads((src / "draft.json").read_text())
    flags = json.loads((src / "db_check.json").read_text()) if (src / "db_check.json").exists() else []
    cited = {c for _, _, cs in items_of(draft) for c in cs}
    uncited = [r for r in pack["evidence"] if r["evidence_id"].startswith("O") and r["evidence_id"] not in cited]
    lines = "\n".join(f"{k} [{', '.join(cs)}]: {t.replace(chr(10), ' ')}" for k, t, cs in items_of(draft))
    flag_txt = "\n".join(f"{f['key']} ({f['verdict']}): {f['reason']}" for f in flags) or "none"
    user = (f"Case: {pack['case']['prompt']} (adult)\n\nSections:\n" + "\n".join(f"- {k}: {d}" for k, d in SECTIONS)
            + f"\n\nCurrent draft (key [citations]: text):\n{lines}\n\nDraft gaps:\n- " + "\n- ".join(draft["gaps"])
            + f"\n\nChecker flags (advisory; verify against the evidence):\n{flag_txt}"
            + "\n\nO groups the draft never cites: " + ", ".join(f"{r['evidence_id']} ({r['title']})" for r in uncited)
            + f"\n\nEvidence pack:\n\n{render_pack(pack)}")
    return pack, user, len(uncited)


def revise(cli, spend, slug):
    pack, user, n_uncited = build_prompt(slug)
    ids = [r["evidence_id"] for r in pack["evidence"]]
    spend.check(0.80)
    t0 = time.time()
    with cli.beta.messages.stream(
        model=OPUS, max_tokens=64000, system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": revise_schema(ids)}},
        messages=[{"role": "user", "content": user}],
    ) as stream:
        resp = stream.get_final_message()
    usd = spend.add(OPUS, resp.usage, f"revise:{slug}")
    if resp.stop_reason == "refusal":
        raise SystemExit(f"{slug}: refused ({resp.stop_details})")
    out = json.loads(text_of(resp))
    valid = set(ids) | {K}
    bad = 0
    for rows in [*out["sections"].values(), out["pimp_questions"], out["must_know"]]:
        for r in rows:
            keep = [c for c in r["citations"] if c in valid]
            bad += len(r["citations"]) - len(keep)
            r["citations"] = keep
    for sec in out["sections"]:
        out["sections"][sec] = [r for r in out["sections"][sec] if r["citations"]]
    out["pimp_questions"] = [q for q in out["pimp_questions"] if q["citations"]]
    out["must_know"] = [m for m in out["must_know"] if m["citations"]]
    # K is only allowed alone, and only in technique sections.
    for sec, rows in out["sections"].items():
        for r in rows:
            if K in r["citations"] and (len(r["citations"]) > 1 or sec not in K_SECTIONS):
                r["citations"] = [c for c in r["citations"] if c != K] or [K]
    out["suspect_claims"] = [g[len("SUSPECT "):] for g in out["gaps"] if g.startswith("SUSPECT ")]
    out["gaps"] = [g for g in out["gaps"] if not g.startswith("SUSPECT ")]
    out["pimp_questions"] = [q for q in out["pimp_questions"] if q["citations"] != [K]]
    out["must_know"] = [m for m in out["must_know"] if K not in m["citations"]]
    out["meta"] = {"model": resp.model, "stop_reason": resp.stop_reason, "seconds": round(time.time() - t0, 1),
                   "usd": round(usd, 4), "in": resp.usage.input_tokens, "out": resp.usage.output_tokens,
                   "uncited_o_before": n_uncited, "invalid_citations_dropped": bad}
    d = run_dir(slug)
    write(d / "evidence.json", pack)
    write(d / "draft.json", out)
    n = sum(len(v) for v in out["sections"].values())
    n_k = sum(1 for v in out["sections"].values() for r in v if r["citations"] == [K])
    print(f"{slug}: {n} items ({n_k} K), {len(out['pimp_questions'])} pimp, {len(out['gaps'])} gaps, "
          f"{len(out['suspect_claims'])} suspect claims, {out['meta']['seconds']}s, ${usd:.3f}")


def main():
    cli, spend = client(), Spend()
    for slug in sys.argv[1:] or [c["slug"] for c in CASES]:
        revise(cli, spend, slug)
    print(f"spend so far ${spend.data['usd']:.3f}")


if __name__ == "__main__":
    main()
