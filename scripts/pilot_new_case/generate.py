"""Stage 2: Opus 5.5 writes a full packet from the evidence pack, citing every line.

    python -m scripts.pilot_new_case.generate [slug ...]
"""
from __future__ import annotations

import json
import sys
import time

from scripts.pilot_new_case.common import CASES, OPUS, VARIANT, Spend, client, run_dir, text_of, write

SECTIONS = [
    ("indications", "Indications and contraindications for surgery"),
    ("setup_positioning", "Anesthesia, positioning, tourniquet, imaging and setup"),
    ("approach", "Incision, landmarks, internervous interval and deep exposure"),
    ("key_steps", "Key operative steps in order, including reduction or repair technique"),
    ("structures_at_risk", "Structures at risk: where they are, when they are at risk, how to protect them"),
    ("implants_and_fixation", "Implant, construct or repair choices and their trade-offs"),
    ("checkpoints", "Intraoperative checks: fluoroscopy views, stability tests, reduction criteria"),
    ("pitfalls", "Common mistakes and complications, with how to avoid them"),
    ("postop", "Postoperative immobilization, weight bearing / motion, rehab milestones, follow-up"),
]

SYSTEM = """You write CasePrep packets: what an orthopaedic resident reads the night before a case so they can follow the operation and answer the attending's questions.

You are given an evidence pack of numbered excerpts (ROCK = AAOS ROCK chapters, M = Miller's Review, Q = Pocket Pimped Q&A, A = AO approach library paraphrases that are not yet clinically reviewed). Write the packet ONLY from these excerpts.

Rules:
- Every item must be fully supported by the excerpts it cites. Cite 1-3 evidence ids per item. Do not add facts from your own knowledge, even if you are sure they are true.
- If an excerpt is about a different procedure, region or patient group (for example a hip sign that shares a name), ignore it.
- When the evidence does not cover something a resident needs for this case, do not write it: name it in `gaps` instead (one short phrase each). Gaps are as useful as content.
- Leave a section empty rather than pad it with generic statements.
- Write short, concrete OR-ready bullets (one fact each, under ~35 words). Prefer numbers, landmarks and named structures over general advice.
- Pimp questions: 8-12 questions an attending would really ask about this case, each answered from the excerpts, mixing anatomy, indications, technique and complications."""

SYSTEM_V2 = """You write CasePrep packets: what an orthopaedic resident reads the night before a case so they can follow the operation and answer the attending's questions.

You are given an evidence pack of numbered excerpts:
- O = curated Orthobullets claim groups (the primary, reviewed-for-teaching reference; each group is a set of claims on one point).
- R = AAOS ROCK chapters, M = Miller's Review, Q = Pocket Pimped Q&A (secondary references).
- A = AO approach library paraphrases (not yet clinically reviewed).
Write the packet ONLY from these excerpts.

Rules:
- Every item must be fully supported by the excerpts it cites. Cite 1-3 evidence ids per item, an O id first whenever an O group covers the point. Do not add facts from your own knowledge, even if you are sure they are true.
- When a book excerpt (R, M, Q, A) disagrees with an O group, follow the O group and drop the book's version. When two O groups disagree, give the majority teaching or leave it out and name it in `gaps`.
- Keep every fact in its original context. A result from a comparison (surgery vs therapy, one technique vs another, one population vs another) must not be restated as a general expectation or put in a different section's meaning. Do not copy a book sentence whose subject is a different bone, side, age group or procedure.
- Coverage: work through the O groups. Every group that bears on doing this operation or on what an attending would ask about it (anatomy at risk, positioning, approach, reduction or repair targets, intraoperative tests, implant choice, complications, rehab) should appear as a bullet or a pimp question. Skip groups that only concern unrelated diagnosis, imaging trivia or a different procedure.
- If an excerpt is about a different procedure, region or patient group, ignore it. Assume an adult patient unless the case says otherwise; leave pediatric content out.
- Keep the source's qualifiers (generally, usually, may, suggests); never make a relative statement absolute.
- State each threshold, algorithm and timeline once, in one consistent form across sections and pimp answers. Put key_steps in operative order.
- When the evidence does not cover something a resident needs for this case, do not write it: name it in `gaps` instead (one short phrase each).
- Leave a section empty rather than pad it with generic statements.
- Write short, concrete OR-ready bullets (one fact each, under ~35 words). Prefer numbers, landmarks and named structures over general advice.
- Pimp questions: 10-15 questions an attending would really ask about this case, each answered from the excerpts, mixing anatomy, indications, technique and complications."""


def schema(ids):
    item = {
        "type": "object", "additionalProperties": False, "required": ["text", "citations"],
        "properties": {"text": {"type": "string"},
                       "citations": {"type": "array", "items": {"type": "string", "enum": ids}}},
    }
    return {
        "type": "object", "additionalProperties": False,
        "required": ["sections", "pimp_questions", "gaps"],
        "properties": {
            "sections": {
                "type": "object", "additionalProperties": False,
                "required": [k for k, _ in SECTIONS],
                "properties": {k: {"type": "array", "items": item} for k, _ in SECTIONS},
            },
            "pimp_questions": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["question", "answer", "citations"],
                "properties": {"question": {"type": "string"}, "answer": {"type": "string"},
                               "citations": {"type": "array", "items": {"type": "string", "enum": ids}}},
            }},
            "gaps": {"type": "array", "items": {"type": "string"}},
        },
    }


def render_pack(pack):
    lines = []
    for row in pack["evidence"]:
        lines.append(f"[{row['evidence_id']}] {row['source']} — {row['title']} ({row['locator']})\n{row['text']}")
    return "\n\n".join(lines)


def generate(cli, spend, slug):
    pack = json.loads((run_dir(slug) / "evidence.json").read_text())
    ids = [r["evidence_id"] for r in pack["evidence"]]
    section_list = "\n".join(f"- {k}: {d}" for k, d in SECTIONS)
    user = (f"Case: {pack['case']['prompt']}\n\nSections to fill:\n{section_list}\n\n"
            f"Evidence pack:\n\n{render_pack(pack)}")
    spend.check(0.60 if VARIANT == "v1" else 0.90)
    t0 = time.time()
    with cli.beta.messages.stream(
        model=OPUS, max_tokens=48000, system=SYSTEM if VARIANT == "v1" else SYSTEM_V2,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema(ids)}},
        messages=[{"role": "user", "content": user}],
    ) as stream:
        resp = stream.get_final_message()
    usd = spend.add(OPUS, resp.usage, f"generate:{slug}")
    if resp.stop_reason == "refusal":
        raise SystemExit(f"{slug}: refused ({resp.stop_details})")
    draft = json.loads(text_of(resp))
    draft["meta"] = {"model": resp.model, "stop_reason": resp.stop_reason, "seconds": round(time.time() - t0, 1),
                     "usd": round(usd, 4), "in": resp.usage.input_tokens, "out": resp.usage.output_tokens}
    write(run_dir(slug) / "draft.json", draft)
    n = sum(len(v) for v in draft["sections"].values())
    print(f"{slug}: {n} items, {len(draft['pimp_questions'])} pimp Qs, {len(draft['gaps'])} gaps, "
          f"{draft['meta']['seconds']}s, ${usd:.3f}")


def main():
    cli, spend = client(), Spend()
    slugs = sys.argv[1:] or [c["slug"] for c in CASES]
    for slug in slugs:
        generate(cli, spend, slug)
    print(f"spend so far ${spend.data['usd']:.3f}")


if __name__ == "__main__":
    main()
