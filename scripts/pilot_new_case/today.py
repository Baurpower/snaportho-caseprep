"""Stage 4: what the live v1.3 pipeline shows today for each pilot case.

Ankle, rotator cuff and Galeazzi come from the 12-02 live audit streams
(pilot_out/_probes/*.sse). Distal biceps and Achilles were not probed; for them
we reproduce the pimp-question fallback locally from the bundled bank (live
uses Pinecone, so the questions will differ).

    python -m scripts.pilot_new_case.today
"""
from __future__ import annotations

import json

from scripts.pilot_new_case.common import OUT, write

PROBES = {"bimalleolar_ankle_orif": "03", "rotator_cuff_repair": "04", "galeazzi_fracture_orif": "11"}
PROMPTS = {"distal_biceps_tendon_repair": ("distal biceps tendon repair", "elbow"),
           "achilles_tendon_repair": ("Achilles tendon rupture repair", "ankle")}


def parse(path):
    events, cur = [], None
    for line in path.read_text().splitlines():
        if line.startswith("event: "):
            cur = line[7:]
        elif line.startswith("data: "):
            try:
                events.append((cur, json.loads(line[6:])))
            except json.JSONDecodeError:
                pass
    return events


def from_probe(slug, num):
    ev = parse(OUT / "_probes" / f"{num}.sse")
    sections = [d.get("section_id") for e, d in ev if e == "section" and d.get("section_id") != "sources"]
    pimp = next((d.get("items") or [] for e, d in ev if e == "section" and d.get("section_id") == "pimp_questions"), [])
    errors = [d.get("reason") for e, d in ev if e == "section_error"]
    core = next((d for e, d in ev if e == "core_done"), {})
    return {"source": "live v1.3 stream, 2026-12-02 audit", "sections": sections, "errors": errors,
            "omitted": core.get("omitted_sections", []),
            "pimp_questions": [{"question": p.get("question"), "answer": p.get("answer")} for p in pimp]}


def local(slug, prompt, region):
    from caseprep.services.rag_retrieval import bundled_semantic_qas, normalize_query
    rows = bundled_semantic_qas(normalize_query({"search_text": prompt, "procedures": [slug], "region": region}), limit=15)
    return {"source": "approximation: no approach content for this slug, so live shows pimp questions only; "
                      "questions below are the local bundled-bank fallback (live uses Pinecone)",
            "sections": ["pimp_questions"], "errors": ["Essentials are temporarily unavailable."],
            "omitted": ["setup", "approach", "anatomy", "operative_flow", "postop", "essentials"],
            "pimp_questions": [{"question": r.get("question"), "answer": r.get("answer")} for r in rows]}


def main():
    for slug, num in PROBES.items():
        write(OUT / slug / "today.json", from_probe(slug, num))
    for slug, (prompt, region) in PROMPTS.items():
        write(OUT / slug / "today.json", local(slug, prompt, region))
    for slug in [*PROBES, *PROMPTS]:
        t = json.loads((OUT / slug / "today.json").read_text())
        print(slug, "sections", t["sections"], "pimp", len(t["pimp_questions"]), "errors", t["errors"])


if __name__ == "__main__":
    main()
