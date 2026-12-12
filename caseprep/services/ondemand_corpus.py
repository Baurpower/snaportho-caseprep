"""Evidence corpus for on-demand briefs: Boards topics/facts/practice/guidance,
ROCK + Miller's book passages (BM25) and the approved approach library.

Built offline by scripts/briefs/export_ondemand_corpus.py into
CASEPREP_ONDEMAND_CORPUS_DIR (default ~/caseprep-runtime/corpus), outside the
checkout: the book passages are licensed text and are never committed. Loaded lazily (the first on-demand build pays ~5 s
to index ~29k book chunks); nothing here calls a model.
"""
from __future__ import annotations

import gzip
import json
import os
import math
import re
import threading
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.getenv("CASEPREP_ONDEMAND_CORPUS_DIR", "~/caseprep-runtime/corpus")).expanduser()
APPROACHES = ROOT / "data" / "approach_library" / "authored"

# Same limits as scripts/briefs/export_board.py, so on-demand boards match curated ones.
PRACTICE_LIMIT = 10
FACT_LIMIT = 30
GUIDANCE_LIMIT = 6
TIER_RANK = {"core": 0, "high": 1, "standard": 2, "also": 3}
STRENGTH_RANK = {"strong": 0, "moderate": 1, "limited": 2, "consensus": 3}
# Same book budget as the new-case pilot whose drafts the curated briefs were written from.
ROCK_K, ROCK_PER_CHAPTER, MILLERS_K = 18, 4, 8

STOP = set("""the and for with that this from are was were has have had not but its into than then
which when where while also may can will should would could their there these those such been being
after before during over under between about other more most less least very each both only same""".split())

_lock = threading.Lock()


def tokens(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) >= 3 and w not in STOP]


def available() -> bool:
    return (DATA / "board_corpus.json.gz").is_file() and (DATA / "books.jsonl.gz").is_file()


@lru_cache(maxsize=1)
def board_corpus() -> Dict[str, Any]:
    with gzip.open(DATA / "board_corpus.json.gz", "rt", encoding="utf-8") as fh:
        return json.load(fh)


class _BM25:
    """BM25 over an inverted index (scoring touches only documents that share a query term)."""

    def __init__(self, docs: List[str], k1: float = 1.4, b: float = 0.75):
        self.post: Dict[str, List[tuple]] = defaultdict(list)
        self.lens: List[int] = []
        for i, d in enumerate(docs):
            c = Counter(tokens(d))
            self.lens.append(sum(c.values()))
            for t, f in c.items():
                self.post[t].append((i, f))
        n = len(docs)
        self.avg = sum(self.lens) / max(1, n)
        self.idf = {t: math.log(1 + (n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in self.post.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> Dict[int, float]:
        out: Dict[int, float] = defaultdict(float)
        for t in set(tokens(query)):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i, f in self.post[t]:
                out[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg))
        return out


_books: Optional[Dict[str, Any]] = None


def _book_index() -> Dict[str, Any]:
    global _books
    with _lock:
        if _books is None:
            rows = []
            with gzip.open(DATA / "books.jsonl.gz", "rt", encoding="utf-8") as fh:
                for line in fh:
                    rows.append(json.loads(line))
            parts = {}
            for name, keep in (("rock", lambda r: r["src"] == "ROCK"), ("millers", lambda r: r["src"] != "ROCK")):
                sub = [r for r in rows if keep(r)]
                parts[name] = (sub, _BM25([r["text"] for r in sub]))
            _books = parts
        return _books


def _top(rows: List[dict], bm: _BM25, queries: Iterable[str], k: int, per_group: Optional[int] = None) -> List[dict]:
    totals: Dict[int, float] = defaultdict(float)
    for q in queries:
        for i, s in bm.scores(q).items():
            totals[i] += s
    picked, per = [], defaultdict(int)
    for i in sorted(totals, key=lambda i: -totals[i]):
        if totals[i] <= 0 or len(picked) >= k:
            break
        g = rows[i].get("group")
        if per_group and per[g] >= per_group:
            continue
        per[g] += 1
        picked.append(rows[i])
    return picked


def book_passages(queries: List[str]) -> List[dict]:
    idx = _book_index()
    rock, rock_bm = idx["rock"]
    mil, mil_bm = idx["millers"]
    return _top(rock, rock_bm, queries, ROCK_K, ROCK_PER_CHAPTER) + _top(mil, mil_bm, queries, MILLERS_K)


def topic_listing() -> List[Dict[str, str]]:
    topics = board_corpus()["topics"]
    return [{"key": k, "name": t["name"], "domain": t.get("domain") or ""} for k, t in sorted(topics.items())]


def board_for(slug: str, topic_keys: List[str]) -> Dict[str, Any]:
    """The same board shape scripts/briefs/export_board.py writes, for any topic list."""
    c = board_corpus()
    topics, facts = c["topics"], c["facts"]
    keys = [k for k in topic_keys if k in topics]
    ordered, seen = [], set()
    for rank, key in enumerate(keys):
        topic = topics[key]
        ids = list(topic.get("know") or [])
        for path in topic.get("paths") or []:
            ids += c["facts_by_path"].get(path, [])
        for fid in ids:
            if fid in seen or fid not in facts:
                continue
            seen.add(fid)
            ordered.append((rank, fid))
    ordered.sort(key=lambda t: (t[0], TIER_RANK.get(facts[t[1]].get("tier"), 4), -(facts[t[1]].get("tested") or 0)))
    out_facts, practice = [], []
    for _, fid in ordered:
        f = facts[fid]
        if len(out_facts) < FACT_LIMIT:
            out_facts.append({"id": fid, **f})
        rep = c["practice"].get(fid)
        if rep and len(practice) < PRACTICE_LIMIT:
            practice.append({"fact_id": fid, **rep, "tier": f.get("tier"), "tested": f.get("tested") or 0})
    recs, rec_seen = [], set()
    for key in keys:
        for path in topics[key].get("paths") or []:
            for rid in c["guidance_by_path"].get(path, []):
                if rid not in rec_seen and rid in c["guidance"]:
                    rec_seen.add(rid)
                    recs.append({"id": rid, **c["guidance"][rid]})
    recs.sort(key=lambda r: STRENGTH_RANK.get(r.get("strength"), 9))
    return {"slug": slug, "topics": keys, "boards_build": c.get("boards_build"), "facts": out_facts,
            "practice": practice, "guidance": recs[:GUIDANCE_LIMIT]}


@lru_cache(maxsize=1)
def approach_catalog() -> Dict[str, Dict[str, Any]]:
    out = {}
    for f in sorted(APPROACHES.glob("*.json")):
        try:
            pkt = json.loads(f.read_text())
        except ValueError:
            continue
        aid = pkt.get("approach_id") or f.stem
        out[aid] = pkt
    return out
