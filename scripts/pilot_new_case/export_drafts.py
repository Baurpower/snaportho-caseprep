"""Export the v4 AI-draft packets into the served data directory.

Reads pilot_out/<slug>/v4/{draft,evidence}.json (gitignored: evidence holds licensed excerpts) and writes
data/caseprep/ai_drafts/<slug>.json with the drafted lines, pimp questions and must-knows plus a source
list of titles and locators only (no excerpt text). Certified procedures are never exported.

Hand fixes from grading are applied here so they survive a re-export.

    python -m scripts.pilot_new_case.export_drafts
"""
from __future__ import annotations

import json
import sys
import time

from scripts.pilot_new_case.common import OUT, ROOT, write
from scripts.pilot_new_case.generate import SECTIONS

DEST = ROOT / "data" / "caseprep" / "ai_drafts"
FORMAT_VERSION = 1

# (slug, line key) -> replacement text, or None to drop the line. Keys index the v4 draft as generated.
FIXES = {
    # Graded wrong: the gluteal vessels feed the posterior flap and are not divided.
    ("hip_disarticulation", "structures_at_risk.2"): (
        "Superior gluteal vessels and nerve exit the greater sciatic foramen above piriformis; the inferior "
        "gluteal vessels exit below it. In a posterior-flap disarticulation they supply the gluteal flap, so "
        "preserve them."
    ),
    ("hip_disarticulation", "checkpoints.0"): (
        "Before closure, confirm hemostasis of the femoral, obturator and circumflex vessel stumps, check "
        "bleeding flap edges, and confirm tension-free flap coverage of the acetabulum."
    ),
    # Off-topic lines pulled in by poor topic picks.
    ("hip_disarticulation", "structures_at_risk.1"): None,
    ("hip_disarticulation", "structures_at_risk.3"): None,
    ("hip_disarticulation", "indications.3"): None,
    ("hip_disarticulation", "postop.4"): None,
    ("hip_disarticulation", "pimp.3"): None,
}

SOURCE_LABEL = {
    "O": "Orthobullets",
    "R": "AAOS ROCK",
    "M": "Miller's Review of Orthopaedics, 8th ed.",
    "Q": "Pocket Pimped",
    "A": "AO Surgery Reference approach notes (unreviewed paraphrase)",
}


def _source(row):
    kind = row["evidence_id"][0]
    if kind == "O":
        title = f"{SOURCE_LABEL['O']}: {row['locator']} — {row['title']}"
    elif kind == "R":
        title = f"{SOURCE_LABEL['R']}: {row['title']} ({row['locator']})"
    elif kind == "M":
        title = f"{SOURCE_LABEL['M']} ({row['locator']})"
    elif kind == "Q":
        title = SOURCE_LABEL["Q"]
    else:
        title = f"{SOURCE_LABEL['A']}: {row['title']}"
    return {"title": title, "url": row.get("url") or ""}


def export(slug, certified):
    if slug in certified:
        return None
    d = OUT / slug / "v4"
    if not (d / "draft.json").exists():
        return None
    draft = json.loads((d / "draft.json").read_text())
    evidence = {r["evidence_id"]: r for r in json.loads((d / "evidence.json").read_text())["evidence"]}

    def fixed(key, text):
        if (slug, key) in FIXES:
            return FIXES[(slug, key)]
        return text

    sections = {}
    for sec, _ in SECTIONS:
        rows = []
        for i, r in enumerate(draft["sections"].get(sec) or []):
            text = fixed(f"{sec}.{i}", r["text"])
            if text:
                rows.append({"text": text, "citations": r["citations"]})
        sections[sec] = rows
    pimp = []
    for i, q in enumerate(draft["pimp_questions"]):
        if fixed(f"pimp.{i}", q["answer"]) is None:
            continue
        pimp.append({"question": q["question"], "answer": q["answer"], "citations": q["citations"]})
    must = [{"text": m["text"], "citations": m["citations"]} for m in draft["must_know"]]
    used = {c for rows in [*sections.values(), pimp, must] for r in rows for c in r["citations"] if c != "K"}
    out = {
        "format_version": FORMAT_VERSION,
        "slug": slug,
        "status": "ai_draft",
        "review_label": "AI draft — not reviewed",
        "model": draft["meta"].get("model"),
        "generated_batch": draft["meta"].get("batch"),
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sections": sections,
        "pimp_questions": pimp,
        "must_know": must,
        "gaps": draft.get("gaps") or [],
        "sources": {cid: _source(evidence[cid]) for cid in sorted(used) if cid in evidence},
    }
    write(DEST / f"{slug}.json", out)
    return out


def main():
    sys.path.insert(0, str(ROOT))
    import procedure_registry as reg

    certified = set(reg.CERTIFIED_SLUGS)
    n = 0
    for slug in reg.ALL_SLUGS:
        out = export(slug, certified)
        if out:
            n += 1
    applied = {k for k in FIXES if (DEST / f"{k[0]}.json").exists()}
    print(f"exported {n} drafts to {DEST.relative_to(ROOT)}; {len(applied)} hand fixes applied")


if __name__ == "__main__":
    main()
