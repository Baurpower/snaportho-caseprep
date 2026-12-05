"""Stage 1b (v2): put the curated Orthobullets claims at the front of the evidence pack.

Reads pilot_out/<slug>/db_claims.json (pulled read-only from Supabase claim_org_* for the
active release) and the v1 evidence pack, and writes pilot_out/<slug>/v2/evidence.json with
one "O" item per claim group, ahead of the ROCK / Miller's / Pocket Pimped / AO items.
No API calls.

    python -m scripts.pilot_new_case.ob
"""
from __future__ import annotations

import json
from collections import OrderedDict

from scripts.pilot_new_case.common import CASES, OUT, write


def ob_items(claims):
    groups = OrderedDict()
    for c in claims:
        groups.setdefault((c["topic"], c["group"]), []).append(c)
    items = []
    for i, ((topic, title), rows) in enumerate(groups.items(), 1):
        seen, lines = set(), []
        for r in rows:
            t = " ".join(r["text"].split())
            if t not in seen:
                seen.add(t)
                lines.append(f"- {t}")
        items.append({"source": "Orthobullets claims (curated)", "title": title, "locator": topic,
                      "claim_ids": [r["claim_id"] for r in rows], "text": "\n".join(lines),
                      "evidence_id": f"O{i}"})
    return items


def main():
    for case in CASES:
        slug = case["slug"]
        v1 = json.loads((OUT / slug / "evidence.json").read_text())
        claims = json.loads((OUT / slug / "db_claims.json").read_text())
        ob = ob_items(claims)
        pack = {"case": case, "plan": v1["plan"], "evidence": ob + v1["evidence"]}
        write(OUT / slug / "v2" / "evidence.json", pack)
        chars = sum(len(r["text"]) for r in pack["evidence"])
        print(f"{slug}: {len(ob)} OB groups ({len(claims)} claims) + {len(v1['evidence'])} book items, {chars} chars")


if __name__ == "__main__":
    main()
