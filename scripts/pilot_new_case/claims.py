"""Stage 0: map a procedure to Orthobullets claim topics and pull its claims (read-only).

For the pilot the topics were picked by hand. To scale to every uncertified procedure,
a Haiku call picks the topics from the active claim-organization release, and the claims
are pulled with read-only PostgREST GETs using the web repo's service-role key.

    python -m scripts.pilot_new_case.claims --map            # Haiku topic picks -> topics_auto.json, compare with hand picks
    python -m scripts.pilot_new_case.claims --pull [slug ...] # pull claims for the picked topics -> db_claims.json
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

from scripts.pilot_new_case.common import CASES, HAIKU, OUT, WEB_ENV, Spend, client, text_of, write

RELEASE = "organization-v2-18ae1083dec25eb2a686"
MAX_TOPICS = 5

# What the pilot used (chosen by hand), kept to measure the automatic picks against.
HAND_TOPICS = {
    "distal_biceps_tendon_repair": ["distal-biceps-avulsion"],
    "achilles_tendon_repair": ["achilles-tendon-rupture"],
    "rotator_cuff_repair": ["rotator-cuff-tears", "shoulder-arthroscopy-indications-and-approach"],
    "bimalleolar_ankle_orif": ["ankle-fractures", "high-ankle-sprain-and-syndesmosis-injury"],
    "galeazzi_fracture_orif": ["galeazzi-fractures", "radius-and-ulnar-shaft-fractures", "volar-approach-to-radius-henry",
                               "dorsal-approach-to-radius-thompson", "distal-radial-ulnar-joint-druj-injuries"],
}


def _env():
    env = {}
    for line in WEB_ENV.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k] = v.strip().strip('"')
    return (env.get("NEXT_PUBLIC_SUPABASE_URL") or env.get("SUPABASE_URL")), env["SUPABASE_SERVICE_ROLE_KEY"]


def get(path):
    url, key = _env()
    req = urllib.request.Request(f"{url}/rest/v1/{path}", headers={"apikey": key, "Authorization": f"Bearer {key}"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def topic_catalog():
    cache = OUT / "_topics.json"
    if cache.exists():
        return json.loads(cache.read_text())
    rows, off = [], 0
    while True:
        page = get(f"claim_org_topics?select=topic_key,name,domain&release_id=eq.{RELEASE}"
                   f"&order=topic_key&limit=1000&offset={off}")
        rows += page
        if len(page) < 1000:
            break
        off += 1000
    write(cache, rows)
    return rows


def pick_topics(cli, spend, prompt, catalog):
    keys = sorted(r["topic_key"] for r in catalog)
    listing = "\n".join(f"{r['topic_key']} | {r['name']} | {r['domain']}" for r in catalog)
    schema = {"type": "object", "additionalProperties": False, "required": ["topics"],
              "properties": {"topics": {"type": "array", "items": {"type": "string"}}}}
    spend.check(0.02)
    resp = cli.messages.create(
        model=HAIKU, max_tokens=2000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": (
            f"A resident is preparing for this operation: {prompt}\n\n"
            f"Pick 1-{MAX_TOPICS} topics from the list below whose content they need: the injury or condition "
            "being treated, and any topic about the surgical approach or technique used. Most relevant first. "
            "Do not pick neighbouring conditions or other procedures.\n\n" + listing)}],
    )
    spend.add(HAIKU, resp.usage, f"topics:{prompt}")
    valid = set(keys)  # 837 keys is too large an enum to compile; validate after instead
    return [t for t in json.loads(text_of(resp))["topics"] if t in valid][:MAX_TOPICS]


def chunked(xs, n=80):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def pull(topics):
    out = []
    for key in topics:
        groups = get(f"claim_org_groups?select=group_id,title&release_id=eq.{RELEASE}"
                     f"&topic_key=eq.{urllib.parse.quote(key)}&limit=500")
        title = {g["group_id"]: g["title"] for g in groups}
        members = []
        for ids in chunked(list(title)):
            members += get(f"claim_org_members?select=claim_id,group_id,claim_version_id,role&release_id=eq.{RELEASE}"
                           f"&group_id=in.({','.join(ids)})&limit=5000")
        texts = {}
        for ids in chunked([m["claim_version_id"] for m in members]):
            for r in get(f"educational_claim_versions?select=id,claim_text,review_status&id=in.({','.join(ids)})&limit=5000"):
                texts[r["id"]] = r
        for m in members:
            t = texts.get(m["claim_version_id"])
            if t:
                out.append({"topic": key, "group": title[m["group_id"]], "role": m["role"], "claim_id": m["claim_id"],
                            "text": t["claim_text"], "review_status": t["review_status"]})
    return out


def main():
    args = sys.argv[1:]
    if "--map" in args:
        cli, spend, catalog = client(), Spend(), topic_catalog()
        result = {}
        for case in CASES:
            auto = pick_topics(cli, spend, case["prompt"], catalog)
            hand = HAND_TOPICS.get(case["slug"], [])
            result[case["slug"]] = {"auto": auto, "hand": hand}
            hit = len(set(auto) & set(hand))
            print(f"{case['slug']}: auto={auto}\n    hand={hand}  overlap {hit}/{len(hand)}")
        write(OUT / "topics_auto.json", result)
        print(f"spend so far ${spend.data['usd']:.3f}")
    if "--pull" in args:
        picks = json.loads((OUT / "topics_auto.json").read_text())
        for slug in [a for a in args if not a.startswith("--")] or [c["slug"] for c in CASES]:
            claims = pull(picks[slug]["auto"])
            write(OUT / slug / "db_claims_auto.json", claims)
            print(f"{slug}: {len(claims)} claims")


if __name__ == "__main__":
    main()
