"""Stage 1: build a source-quoted evidence pack per pilot case.

Sources (all local): AAOS ROCK chapter text, Miller's Review pages, AO approach
library claims (unreviewed paraphrases), and the bundled Pocket Pimped Q&A bank.
A Haiku planning call writes search queries and picks approach packets, so the
whole stage is automatable for any procedure name.

    python -m scripts.pilot_new_case.evidence
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

from scripts.pilot_new_case.common import (
    APPROACHES, CASES, HAIKU, MILLERS, OUT, PP_BANK, ROCK_DIR, Spend, client, text_of, tokens, write,
)

CHUNK = 1400
ROCK_K, ROCK_PER_CHAPTER, MILLERS_K, PP_K = 18, 4, 8, 15


class BM25:
    def __init__(self, docs, k1=1.4, b=0.75):
        self.docs = [Counter(tokens(d)) for d in docs]
        self.lens = [sum(c.values()) for c in self.docs]
        self.avg = sum(self.lens) / max(1, len(self.lens))
        df = Counter(t for c in self.docs for t in c)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def score(self, query: str):
        q = set(tokens(query))
        out = []
        for i, c in enumerate(self.docs):
            s = 0.0
            for t in q:
                if t in c:
                    f = c[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg))
            out.append(s)
        return out


def chunks(text: str):
    text = " ".join(text.split())
    step = CHUNK - 200
    return [text[i:i + CHUNK] for i in range(0, max(1, len(text) - 200), step)] or [text]


def load_rock():
    rows = []
    for f in sorted(ROCK_DIR.glob("*.json")):
        ch = json.loads(f.read_text())
        for page in ch.get("pages") or []:
            for c in chunks(page.get("text") or ""):
                if len(c) > 300:
                    rows.append({"source": "ROCK", "title": ch["title"], "chapter_id": ch["id"],
                                 "locator": f"p.{page['pdf_page']}", "url": ch.get("url"), "text": c})
    return rows


def load_millers():
    data = json.loads(MILLERS.read_text())
    rows = []
    for page in data["pages"]:
        for c in chunks(page.get("text") or ""):
            if len(c) > 300:
                rows.append({"source": "Miller's Review 8e", "title": "Miller's Review of Orthopaedics",
                             "locator": f"printed p.{page.get('printed_page')}", "text": c})
    return rows


def load_pp():
    rows = []
    for line in PP_BANK.read_text().splitlines():
        r = json.loads(line)
        q, a, extra = r.get("question", ""), r.get("answer", ""), r.get("additional_info", "")
        rows.append({"source": "Pocket Pimped", "title": "Pocket Pimped Q&A", "locator": q[:80],
                     "text": f"Q: {q}\nA: {a}" + (f"\nNote: {extra}" if extra else "")})
    return rows


def approach_catalog():
    cat = {}
    for f in sorted(APPROACHES.glob("*.json")):
        p = json.loads(f.read_text())
        cat[p["approach_id"]] = p
    return cat


PLAN_SCHEMA_BASE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["search_queries", "approach_ids"],
    "properties": {
        "search_queries": {"type": "array", "items": {"type": "string"}},
        "approach_ids": {"type": "array", "items": {"type": "string"}},
    },
}


def plan(cli, spend, case, catalog):
    names = "\n".join(f"{aid} | {p['name']}" for aid, p in catalog.items())
    schema = json.loads(json.dumps(PLAN_SCHEMA_BASE))
    schema["properties"]["approach_ids"]["items"] = {"type": "string", "enum": sorted(catalog)}
    prompt = (
        f"Procedure a resident is preparing for: {case['prompt']}\n\n"
        "1. Write 6 short keyword search queries (4-10 words each) to find textbook passages on: "
        "indications, surgical technique and approach, structures at risk and complications, "
        "fixation or repair construct, rehabilitation, and classic exam facts for this procedure.\n"
        "2. From the approach library below, pick 0-3 approach_ids that are the surgical exposure "
        "actually used for this procedure. Pick none if nothing fits; never pick a merely nearby one.\n\n"
        f"Approach library (id | name):\n{names}"
    )
    spend.check(0.05)
    resp = cli.messages.create(
        model=HAIKU, max_tokens=4000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": prompt}],
    )
    spend.add(HAIKU, resp.usage, f"plan:{case['slug']}")
    return json.loads(text_of(resp))


def top(rows, bm, queries, k, per_group=None, group_key=None):
    totals = [0.0] * len(rows)
    for q in queries:
        for i, s in enumerate(bm.score(q)):
            totals[i] += s
    order = sorted(range(len(rows)), key=lambda i: -totals[i])
    picked, per = [], defaultdict(int)
    for i in order:
        if totals[i] <= 0 or len(picked) >= k:
            break
        g = rows[i].get(group_key) if group_key else None
        if per_group and per[g] >= per_group:
            continue
        per[g] += 1
        picked.append(rows[i])
    return picked


def approach_rows(p):
    srcs = {s["source_id"]: s for s in p.get("sources") or []}
    rows = []
    for c in p.get("claims") or []:
        s = srcs.get((c.get("source_ids") or [None])[0]) or {}
        rows.append({"source": "AO approach library (unreviewed paraphrase)", "title": p["name"],
                     "locator": c["claim_id"], "url": s.get("url"), "text": c["text"]})
    return rows


def main():
    cli, spend = client(), Spend()
    catalog = approach_catalog()
    print("indexing sources...")
    rock, millers, pp = load_rock(), load_millers(), load_pp()
    bm_rock, bm_mil, bm_pp = BM25([r["text"] for r in rock]), BM25([r["text"] for r in millers]), BM25([r["text"] for r in pp])
    print(f"ROCK {len(rock)} chunks, Miller's {len(millers)}, PP {len(pp)}, approaches {len(catalog)}")
    for case in CASES:
        pl = plan(cli, spend, case, catalog)
        queries = [case["prompt"], *pl["search_queries"]]
        ev = []
        ev += top(rock, bm_rock, queries, ROCK_K, ROCK_PER_CHAPTER, "chapter_id")
        ev += top(millers, bm_mil, queries, MILLERS_K)
        ev += top(pp, bm_pp, queries, PP_K)
        for aid in pl["approach_ids"]:
            ev += approach_rows(catalog[aid])
        prefix = {"ROCK": "R", "Miller's Review 8e": "M", "Pocket Pimped": "Q"}
        counts = Counter()
        for row in ev:
            p = prefix.get(row["source"], "A")
            counts[p] += 1
            row["evidence_id"] = f"{p}{counts[p]}"
        pack = {"case": case, "plan": pl, "evidence": ev}
        write(OUT / case["slug"] / "evidence.json", pack)
        print(f"{case['slug']}: {dict(counts)} approaches={pl['approach_ids']} chars={sum(len(r['text']) for r in ev)}")
    print(f"spend so far ${spend.data['usd']:.3f}")


if __name__ == "__main__":
    main()
