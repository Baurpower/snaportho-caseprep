"""Export the evidence corpus that on-demand briefs use on the server.

On-demand briefs (caseprep/services/ondemand_briefs.py) build a brief at request
time for a procedure the registry does not know. They need the same evidence
the offline pipeline had, packed into the repo so the EC2 checkout carries it:

  $CASEPREP_ONDEMAND_CORPUS_DIR/board_corpus.json.gz (default ~/caseprep-runtime/corpus)
      Boards topics (key, name, domain, paths, knowList), their ranked facts,
      CORTEX practice reps and AAOS guidance, read from snaportho-web origin/main
      (same files scripts/briefs/export_board.py reads).
  $CASEPREP_ONDEMAND_CORPUS_DIR/books.jsonl.gz (licensed text: never commit)
      ROCK chapters and Miller's Review pages, chunked for BM25 retrieval (same
      chunking as the 2026-12-05 new-case pilot).

No API calls. Re-run after a Boards build or a ROCK corpus refresh:

    python scripts/briefs/export_ondemand_corpus.py [--web ../snaportho-web] [--ref origin/main]
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Outside the checkout: the bundle holds textbook passages (ROCK, Miller's) that
# must not be committed. Copy it to the server's CASEPREP_ONDEMAND_CORPUS_DIR.
OUT = Path(os.getenv("CASEPREP_ONDEMAND_CORPUS_DIR", "~/caseprep-runtime/corpus")).expanduser()
ROCK_DIR = ROOT.parent / "snaportho-web-claimorg" / "data" / "rock-corpus" / "chapters"
MILLERS = ROOT.parent / "snaportho-web" / "tmp" / "millers-enrichment" / "index" / "millers-corpus.json"
CHUNK = 1400
MIN_CHUNK = 300


def chunks(text: str) -> list[str]:
    text = " ".join(str(text or "").split())
    step = CHUNK - 200
    return [text[i:i + CHUNK] for i in range(0, max(1, len(text) - 200), step)] or [text]


def load_web(web: Path, ref: str, name: str):
    raw = subprocess.run(["git", "-C", str(web), "show", f"{ref}:src/lib/boards/data/{name}"],
                         check=True, capture_output=True).stdout
    return json.loads(raw)


def board_corpus(web: Path, ref: str) -> dict:
    index = load_web(web, ref, "topic-index.json")
    facts_by_path = load_web(web, ref, "facts.json")["facts"]
    items = load_web(web, ref, "workout-items.json")["items"]
    guidance = load_web(web, ref, "guidance.json")
    topics = {}
    for key, t in index["topics"].items():
        topics[key] = {"name": t.get("label") or key, "domain": t.get("domain"),
                       "paths": t.get("paths") or [], "know": t.get("knowList") or []}
    facts, practice = {}, {}
    for fs in facts_by_path.values():
        for f in fs:
            facts[f["id"]] = {"label": f.get("label"), "statement": f.get("statement"),
                              "tier": f.get("tier"), "tested": f.get("tested") or 0}
            rep = (items.get(f["id"]) or {}).get("rep")
            if rep and rep.get("stem") and len(rep.get("choices") or []) >= 3:
                practice[f["id"]] = {"stem": rep["stem"], "choices": rep["choices"], "answer": rep["answer"],
                                     "why": rep.get("why") or "", "trap": rep.get("trap"),
                                     "trap_why": rep.get("trapWhy") or ""}
    recs = {rid: {"statement": r.get("statement"), "strength": r.get("strength"), "kind": r.get("kind"),
                  "direction": r.get("direction"), "guideline": (r.get("guideline") or {}).get("title"),
                  "year": (r.get("guideline") or {}).get("year"), "url": r.get("url")}
            for rid, r in guidance["items"].items()}
    return {"boards_build": index.get("buildVersion"), "topics": topics,
            "facts_by_path": {p: [f["id"] for f in fs] for p, fs in facts_by_path.items()},
            "facts": facts, "practice": practice, "guidance": recs, "guidance_by_path": guidance["byTopic"]}


def books() -> list[dict]:
    rows = []
    for f in sorted(ROCK_DIR.glob("*.json")):
        ch = json.loads(f.read_text())
        for page in ch.get("pages") or []:
            for c in chunks(page.get("text")):
                if len(c) > MIN_CHUNK:
                    rows.append({"src": "ROCK", "title": ch["title"], "group": ch["id"],
                                 "loc": f"p.{page['pdf_page']}", "text": c})
    for page in json.loads(MILLERS.read_text())["pages"]:
        for c in chunks(page.get("text")):
            if len(c) > MIN_CHUNK:
                rows.append({"src": "Miller's Review 8e", "title": "Miller's Review of Orthopaedics",
                             "group": "millers", "loc": f"printed p.{page.get('printed_page')}", "text": c})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default=str(ROOT.parent / "snaportho-web"))
    ap.add_argument("--ref", default="origin/main")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    board = board_corpus(Path(args.web), args.ref)
    with gzip.open(OUT / "board_corpus.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(board, fh, ensure_ascii=False, separators=(",", ":"))
    rows = books()
    with gzip.open(OUT / "books.jsonl.gz", "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"topics {len(board['topics'])} facts {len(board['facts'])} practice {len(board['practice'])} "
          f"guidance {len(board['guidance'])}; book chunks {len(rows)} "
          f"(ROCK {sum(r['src'] == 'ROCK' for r in rows)})")
    for p in sorted(OUT.glob("*.gz")):
        print(p.name, f"{p.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
