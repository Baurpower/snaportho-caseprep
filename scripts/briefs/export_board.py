"""Export per-procedure board content for CasePrep (no API calls).

Reads the Boards build data from snaportho-web origin/main (git show), joins
procedure slug -> curated topics (data/caseprep/briefs/topic_map.json) ->
topic paths -> ranked facts -> CORTEX exam reps, and AAOS guideline
recommendations by topic path. Writes data/caseprep/briefs/board/<slug>.json.

    python scripts/briefs/export_board.py [--web ../snaportho-web] [--ref origin/main]
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "caseprep" / "briefs" / "board"
TOPIC_MAP = ROOT / "data" / "caseprep" / "briefs" / "topic_map.json"
PRACTICE_LIMIT = 10
FACT_LIMIT = 30
GUIDANCE_LIMIT = 6
TIER_RANK = {"core": 0, "high": 1, "standard": 2, "also": 3}
STRENGTH_RANK = {"strong": 0, "moderate": 1, "limited": 2, "consensus": 3}


def load(web: Path, ref: str, name: str):
    raw = subprocess.run(["git", "-C", str(web), "show", f"{ref}:src/lib/boards/data/{name}"],
                         check=True, capture_output=True).stdout
    return json.loads(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default=str(ROOT.parent / "snaportho-web"))
    ap.add_argument("--ref", default="origin/main")
    args = ap.parse_args()
    web = Path(args.web)
    topics = load(web, args.ref, "topic-index.json")["topics"]
    facts_by_path = load(web, args.ref, "facts.json")["facts"]
    items = load(web, args.ref, "workout-items.json")["items"]
    guidance = load(web, args.ref, "guidance.json")
    build = load(web, args.ref, "topic-index.json").get("buildVersion")
    fact_by_id = {f["id"]: f for fs in facts_by_path.values() for f in fs}
    topic_map = {k: v for k, v in json.loads(TOPIC_MAP.read_text()).items() if not k.startswith("_")}
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for slug, topic_keys in sorted(topic_map.items()):
        ordered, seen = [], set()
        for rank_topic, key in enumerate(topic_keys):
            topic = topics[key]
            ids = list(topic.get("knowList") or [])
            for path in topic.get("paths") or []:
                ids += [f["id"] for f in facts_by_path.get(path, [])]
            for fid in ids:
                if fid in seen or fid not in fact_by_id:
                    continue
                seen.add(fid)
                ordered.append((rank_topic, fid))
        # Primary topic first, then exam weight within it.
        ordered.sort(key=lambda t: (t[0], TIER_RANK.get(fact_by_id[t[1]].get("tier"), 4),
                                    -(fact_by_id[t[1]].get("tested") or 0)))
        facts, practice = [], []
        for _, fid in ordered:
            fact = fact_by_id[fid]
            if len(facts) < FACT_LIMIT:
                facts.append({"id": fid, "label": fact.get("label"), "statement": fact.get("statement"),
                              "tier": fact.get("tier"), "tested": fact.get("tested") or 0})
            rep = (items.get(fid) or {}).get("rep")
            if rep and len(practice) < PRACTICE_LIMIT and rep.get("stem") and len(rep.get("choices") or []) >= 3:
                practice.append({
                    "fact_id": fid, "stem": rep["stem"], "choices": rep["choices"], "answer": rep["answer"],
                    "why": rep.get("why") or "", "trap": rep.get("trap"), "trap_why": rep.get("trapWhy") or "",
                    "tier": fact.get("tier"), "tested": fact.get("tested") or 0,
                })
        recs, rec_seen = [], set()
        for key in topic_keys:
            for path in topics[key].get("paths") or []:
                for rid in guidance["byTopic"].get(path, []):
                    if rid not in rec_seen and rid in guidance["items"]:
                        rec_seen.add(rid)
                        recs.append(guidance["items"][rid])
        recs.sort(key=lambda r: STRENGTH_RANK.get(r.get("strength"), 9))
        recs = [{
            "id": r["id"], "statement": r.get("statement"), "strength": r.get("strength"), "kind": r.get("kind"),
            "direction": r.get("direction"), "guideline": (r.get("guideline") or {}).get("title"),
            "year": (r.get("guideline") or {}).get("year"), "url": r.get("url"),
        } for r in recs[:GUIDANCE_LIMIT]]
        out = {"slug": slug, "topics": topic_keys, "boards_build": build, "facts": facts,
               "practice": practice, "guidance": recs}
        (OUT / f"{slug}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        summary[slug] = (len(facts), len(practice), len(recs))
    for slug, counts in summary.items():
        print(slug, *counts)
    print("procedures", len(summary), "with practice", sum(1 for c in summary.values() if c[1]),
          "with guidance", sum(1 for c in summary.values() if c[2]))


if __name__ == "__main__":
    main()
