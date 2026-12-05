"""v4: one-pass packets for every uncertified procedure, under a hard dollar cap.

v3 (generate + senior-editor revise, two Opus calls at high effort, ~$0.75-1.20 a case) graded 0 wrong
lines in 528, but costs too much to run on all 65 uncertified procedures. v4 folds the editor's rules
into a single Opus call, trims the book excerpts, drops the Sonnet db check and the Haiku line check
(grading showed neither catches real errors), and sends the Opus calls through the Message Batches API
(half price).

Stages (all write under pilot_out/<slug>/v4/, ledger in pilot_out/_fleet/spend.json, cap FLEET_CAP_USD):
    python -m scripts.pilot_new_case.fleet list                    # the 65 slugs, which already have v3
    python -m scripts.pilot_new_case.fleet prep [slug ...]         # PAID (Haiku): topics + queries + approaches
    python -m scripts.pilot_new_case.fleet pull [slug ...]         # free: read-only claim pull from Supabase
    python -m scripts.pilot_new_case.fleet evidence [slug ...]     # free: O groups + trimmed books
    python -m scripts.pilot_new_case.fleet estimate [slug ...]     # free: count_tokens -> projected cost
    python -m scripts.pilot_new_case.fleet submit [slug ...]       # PAID (Opus batch), refuses past the cap
    python -m scripts.pilot_new_case.fleet collect                 # fetch finished batches, post-process
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts.pilot_new_case import claims as claims_mod
from scripts.pilot_new_case import evidence as ev_mod
from scripts.pilot_new_case.common import HAIKU, OPUS, OUT, PRICES, ROOT, Spend, client, text_of, write
from scripts.pilot_new_case.generate import SECTIONS, render_pack
from scripts.pilot_new_case.ob import ob_items
from scripts.pilot_new_case.revise import K, K_SECTIONS, revise_schema

FLEET = OUT / "_fleet"
CAP = float(os.getenv("FLEET_CAP_USD", "15"))
EFFORT = os.getenv("FLEET_EFFORT", "medium")
MODEL = os.getenv("FLEET_MODEL", OPUS)
MAX_OUT = 32000           # bounds the worst case at 32k x $10/M (batch) = $0.32 a case on Opus
OUT_GUESS = int(os.getenv("FLEET_OUT_GUESS", "14000"))  # replaced by the gate's measured p90
BATCH = 0.5
V = "v4"

# Trimmed book retrieval: the O groups now carry most of the content.
ROCK_K, ROCK_PER_CHAPTER, MILLERS_K, PP_K = 10, 3, 5, 8
MAX_TOPICS = 5
AO_PER_APPROACH = 15

POPULATION = {
    "ddh_surgery": "pediatric",
    "perthes_disease_surgery": "pediatric",
    "posterior_spinal_fusion_scoliosis": "adolescent",
}


def ledger():
    return Spend(FLEET / "spend.json", cap=CAP)


def vdir(slug):
    return OUT / slug / V


def all_cases():
    sys.path.insert(0, str(ROOT))
    import procedure_registry as reg

    cases = []
    for slug in reg.ALL_SLUGS:
        if slug in reg.CERTIFIED_SLUGS:
            continue
        d = reg.SLUG_TO_DEF[slug]
        pop = POPULATION.get(slug, "adult")
        cases.append({"slug": slug, "prompt": d.display_name, "population": pop,
                      "aliases": list(getattr(d, "aliases", []) or [])[:6]})
    return cases


def pick(cases, args):
    want = [a for a in args if not a.startswith("--")]
    return [c for c in cases if c["slug"] in want] if want else cases


# ---------------------------------------------------------------- prep (one Haiku call per case)

PREP_SCHEMA_BASE = {
    "type": "object", "additionalProperties": False,
    "required": ["topics", "search_queries", "approach_ids"],
    "properties": {
        "topics": {"type": "array", "items": {"type": "string"}},
        "search_queries": {"type": "array", "items": {"type": "string"}},
        "approach_ids": {"type": "array", "items": {"type": "string"}},
    },
}


def prep_one(cli, spend, case, topics, catalog):
    listing = "\n".join(f"{r['topic_key']} | {r['name']} | {r['domain']}" for r in topics)
    names = "\n".join(f"{aid} | {p['name']}" for aid, p in catalog.items())
    schema = json.loads(json.dumps(PREP_SCHEMA_BASE))
    schema["properties"]["approach_ids"]["items"] = {"type": "string", "enum": sorted(catalog)}
    prompt = (
        f"A resident is preparing for this operation: {case['prompt']} ({case['population']} patient). "
        f"Also known as: {', '.join(case['aliases']) or 'n/a'}.\n\n"
        f"1. topics: pick 1-{MAX_TOPICS} topic keys from the TOPICS list whose content they need, most important first: "
        "(a) the injury or condition being treated; (b) every associated injury component or instability the "
        "operation must assess or fix (for example the syndesmosis in an ankle fracture, the DRUJ in a Galeazzi "
        "fracture, the deltoid, an associated ligament); (c) the named surgical approach(es) actually used. Do not "
        "pick neighbouring conditions treated by a different operation, tendinitis/overuse topics for an acute "
        "repair, or general topics (DVT, tourniquet, classification systems).\n"
        "2. search_queries: 6 short keyword queries (4-10 words) to find textbook passages on indications, "
        "technique and approach, structures at risk and complications, fixation or repair construct, rehab, "
        "and classic exam facts for this operation.\n"
        "3. approach_ids: 0-3 ids from the APPROACHES list that are the exposure actually used for this "
        "operation. Pick none if nothing fits; never a merely nearby one.\n\n"
        f"TOPICS (key | name | domain):\n{listing}\n\nAPPROACHES (id | name):\n{names}"
    )
    spend.check(0.01)
    resp = cli.messages.create(
        model=HAIKU, max_tokens=3000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": prompt}],
    )
    spend.add(HAIKU, resp.usage, f"prep:{case['slug']}")
    out = json.loads(text_of(resp))
    valid = {r["topic_key"] for r in topics}
    out["topics"] = [t for t in out["topics"] if t in valid][:MAX_TOPICS]
    write(vdir(case["slug"]) / "prep.json", {"case": case, **out})
    return case["slug"], out


def cmd_prep(cases):
    cli, spend = client(), ledger()
    topics, catalog = claims_mod.topic_catalog(), ev_mod.approach_catalog()
    todo = [c for c in cases if not (vdir(c["slug"]) / "prep.json").exists()]
    spend.check(0.004 * len(todo))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for slug, out in pool.map(lambda c: prep_one(cli, spend, c, topics, catalog), todo):
            print(f"{slug}: topics={out['topics']} approaches={out['approach_ids']}")
    print(f"fleet spend ${ledger().data['usd']:.3f} of ${CAP:.2f}")


# ---------------------------------------------------------------- pull (free, read-only)

def cmd_pull(cases):
    for c in cases:
        d = vdir(c["slug"])
        if (d / "db_claims.json").exists():
            continue
        prep = json.loads((d / "prep.json").read_text())
        rows = claims_mod.pull(prep["topics"])
        write(d / "db_claims.json", rows)
        print(f"{c['slug']}: {len(rows)} claims from {prep['topics']}")


# ---------------------------------------------------------------- evidence (free)

def cmd_evidence(cases):
    catalog = ev_mod.approach_catalog()
    print("indexing sources...")
    rock, millers, pp = ev_mod.load_rock(), ev_mod.load_millers(), ev_mod.load_pp()
    bm_r, bm_m, bm_p = (ev_mod.BM25([r["text"] for r in rows]) for rows in (rock, millers, pp))
    for c in cases:
        d = vdir(c["slug"])
        prep = json.loads((d / "prep.json").read_text())
        claims = json.loads((d / "db_claims.json").read_text())
        queries = [c["prompt"], *prep["search_queries"]]
        books = []
        books += ev_mod.top(rock, bm_r, queries, ROCK_K, ROCK_PER_CHAPTER, "chapter_id")
        books += ev_mod.top(millers, bm_m, queries, MILLERS_K)
        books += ev_mod.top(pp, bm_p, queries, PP_K)
        for aid in prep["approach_ids"]:
            books += ev_mod.approach_rows(catalog[aid])[:AO_PER_APPROACH]
        prefix = {"ROCK": "R", "Miller's Review 8e": "M", "Pocket Pimped": "Q"}
        counts = Counter()
        for row in books:
            p = prefix.get(row["source"], "A")
            counts[p] += 1
            row["evidence_id"] = f"{p}{counts[p]}"
        ob = ob_items(claims)
        pack = {"case": c, "plan": prep, "evidence": ob + books}
        write(d / "evidence.json", pack)
        print(f"{c['slug']}: O{len(ob)} {dict(counts)} chars={sum(len(r['text']) for r in pack['evidence'])}")


# ---------------------------------------------------------------- the one-pass prompt

SYSTEM = """You write CasePrep packets: what an orthopaedic resident reads the night before a case so they can follow the operation and answer the attending's questions. Write it as a senior editor would sign it off.

The evidence pack has numbered excerpts:
- O = curated Orthobullets claim groups: the primary reference. Each group is a set of claims on one point.
- R = AAOS ROCK, M = Miller's Review, Q = Pocket Pimped Q&A: secondary references.
- A = AO approach library paraphrases (not yet clinically reviewed).

Rules:
1. Sources: every item cites 1-3 evidence ids (an O id first when one covers the point) and is fully supported by them. Where a book disagrees with an O group, follow the O group. Where O groups disagree, give the majority teaching or leave it out and name it in `gaps`.
2. Hedges: keep the source's qualifiers (generally, usually, may, suggests, in selected patients). Never turn a relative statement into an absolute one.
3. Context: use each fact in its source's context: population (adult vs child, diabetic vs neuropathic, manual labourer vs desk worker), procedure, comparison arm, fracture pattern. A comparison result is not a general expectation. Do not copy a sentence whose subject is a different bone, side, age group or procedure. Write for the patient population named in the case; leave out content for other age groups.
4. Consistency: every threshold, algorithm and timeline appears once in one consistent form; sections and pimp answers agree.
5. Order: key_steps follow the real operative sequence.
6. Coverage: work through the O groups. Every group that bears on doing this operation or on what an attending would ask (anatomy at risk, setup, approach, reduction or repair targets, intraoperative tests, implant choice, complications, rehab) appears as a bullet or a pimp question. Include the exam signs, imaging findings and classification or sizing that decide whether and how this operation is done, and the salvage options when it cannot be. Skip groups about unrelated diagnoses, imaging trivia or other procedures.
7. Suspect claims: if an O claim is wrong, misattributed, reversed or overstated against mainstream teaching (for example an evidence level the trials do not support), do not use it or cite it, and report it as a `gaps` entry "SUSPECT O<n>: <claim, shortened> -- <reason>".
8. Standard technique: for what the evidence cannot supply in setup_positioning, approach, key_steps, checkpoints, structures_at_risk and postop (anesthesia or block, positioning and padding, tourniquet, incision and landmarks, interval, the repair or fixation steps, closure, splint and routine post-op schedule), you may write standard, widely taught technique from your own knowledge and cite exactly ["K"]. K lines: only what most attendings would agree on; say "per surgeon preference" or give a range where practice varies; no study statistics, evidence levels, eponyms or numbers you are not sure of; never contradict an excerpt; at most 15 K lines; never in indications, outcomes, complication rates, pimp answers or must_know.
9. Organization: most important bullets first in each section; one fact per bullet under ~35 words; each fact in one section only (pimp questions may test facts from the sections); merge near-duplicates; prefer numbers, landmarks and named structures over general advice; leave a section empty rather than pad it.
10. pimp_questions: 10-15 questions an attending would really ask about this case, answered from the excerpts.
11. must_know: the 6-8 points an attending would most expect the resident to know, one sentence each, citing evidence (no K).
12. gaps: what a resident needs that neither the evidence nor safe standard technique covers, one short phrase each, plus the SUSPECT entries."""


def request_for(slug):
    pack = json.loads((vdir(slug) / "evidence.json").read_text())
    c = pack["case"]
    ids = [r["evidence_id"] for r in pack["evidence"]]
    user = (f"Case: {c['prompt']} ({c['population']} patient)\n\nSections to fill:\n"
            + "\n".join(f"- {k}: {d}" for k, d in SECTIONS)
            + f"\n\nEvidence pack:\n\n{render_pack(pack)}")
    params = {
        "model": MODEL, "max_tokens": MAX_OUT, "system": SYSTEM,
        "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": revise_schema(ids)}},
        "messages": [{"role": "user", "content": user}],
    }
    return pack, params


def cost(model, tin, tout, discount=BATCH):
    pin, pout = PRICES[model]
    return (tin * pin + tout * pout) / 1e6 * discount


def cmd_estimate(cases):
    cli = client()
    rows = []
    for c in cases:
        _, p = request_for(c["slug"])
        n = cli.messages.count_tokens(model=p["model"], system=p["system"], messages=p["messages"]).input_tokens
        rows.append((c["slug"], n))
    total_in = sum(n for _, n in rows)
    est = sum(cost(MODEL, n, OUT_GUESS) for _, n in rows)
    worst = sum(cost(MODEL, n, MAX_OUT) for _, n in rows)
    for s, n in rows:
        print(f"{s}: {n} in")
    print(f"{len(rows)} cases, {total_in} input tokens (mean {total_in // max(1, len(rows))}); "
          f"est ${est:.2f} at {OUT_GUESS} out/case, worst ${worst:.2f} at {MAX_OUT}; model {MODEL} effort {EFFORT}, batch")
    write(FLEET / f"estimate_{int(time.time())}.json", {"rows": rows, "est": est, "worst": worst,
                                                        "out_guess": OUT_GUESS, "model": MODEL, "effort": EFFORT})


# ---------------------------------------------------------------- submit / collect (batch)

def cmd_submit(cases):
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    cli, spend = client(), ledger()
    todo = [c for c in cases if not (vdir(c["slug"]) / "draft.json").exists()]
    if not todo:
        return print("nothing to submit")
    reqs, est = [], 0.0
    for c in todo:
        _, p = request_for(c["slug"])
        n = cli.messages.count_tokens(model=p["model"], system=p["system"], messages=p["messages"]).input_tokens
        est += cost(MODEL, n, OUT_GUESS)
        reqs.append(Request(custom_id=c["slug"], params=MessageCreateParamsNonStreaming(**p)))
    pending = sum(b["est"] for b in _batches() if not b.get("collected"))
    spend.check(est + pending)  # refuses if spent + in-flight + this wave would pass the cap
    batch = cli.messages.batches.create(requests=reqs)
    rec = {"id": batch.id, "slugs": [c["slug"] for c in todo], "est": round(est, 3), "model": MODEL,
           "effort": EFFORT, "submitted": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _save_batches(_batches() + [rec])
    print(f"submitted {batch.id}: {len(todo)} cases, est ${est:.2f}")


def _batches():
    f = FLEET / "batches.json"
    return json.loads(f.read_text()) if f.exists() else []


def _save_batches(rows):
    write(FLEET / "batches.json", rows)


def postprocess(out, ids):
    valid = set(ids) | {K}
    bad = 0
    for rows in [*out["sections"].values(), out["pimp_questions"], out["must_know"]]:
        for r in rows:
            keep = [c for c in r["citations"] if c in valid]
            bad += len(r["citations"]) - len(keep)
            r["citations"] = keep
    for sec in out["sections"]:
        rows = [r for r in out["sections"][sec] if r["citations"]]
        for r in rows:  # K only alone, and only in technique sections
            if K in r["citations"] and (len(r["citations"]) > 1 or sec not in K_SECTIONS):
                r["citations"] = [c for c in r["citations"] if c != K] or [K]
        out["sections"][sec] = [r for r in rows if not (r["citations"] == [K] and sec not in K_SECTIONS)]
    out["pimp_questions"] = [q for q in out["pimp_questions"] if q["citations"] and K not in q["citations"]]
    out["must_know"] = [m for m in out["must_know"] if m["citations"] and K not in m["citations"]]
    out["suspect_claims"] = [g[len("SUSPECT "):] for g in out["gaps"] if g.startswith("SUSPECT ")]
    out["gaps"] = [g for g in out["gaps"] if not g.startswith("SUSPECT ")]
    return bad


def cmd_collect():
    cli, spend = client(), ledger()
    rows = _batches()
    for b in rows:
        if b.get("collected"):
            continue
        st = cli.messages.batches.retrieve(b["id"])
        if st.processing_status != "ended":
            print(f"{b['id']}: {st.processing_status} {st.request_counts}")
            continue
        actual = 0.0
        for res in cli.messages.batches.results(b["id"]):
            slug = res.custom_id
            if res.result.type != "succeeded":
                print(f"{slug}: {res.result.type}")
                continue
            msg = res.result.message
            actual += spend.add(b["model"], msg.usage, f"batch:{slug}", discount=BATCH)
            if msg.stop_reason != "end_turn":
                print(f"{slug}: stop_reason {msg.stop_reason}; not written")
                write(vdir(slug) / "failed.json", {"stop_reason": msg.stop_reason, "text": text_of(msg)[:2000]})
                continue
            pack = json.loads((vdir(slug) / "evidence.json").read_text())
            out = json.loads(text_of(msg))
            bad = postprocess(out, [r["evidence_id"] for r in pack["evidence"]])
            out["meta"] = {"model": msg.model, "effort": b["effort"], "in": msg.usage.input_tokens,
                           "out": msg.usage.output_tokens, "usd": round(cost(b["model"], msg.usage.input_tokens,
                                                                               msg.usage.output_tokens), 4),
                           "invalid_citations_dropped": bad, "batch": b["id"]}
            write(vdir(slug) / "draft.json", out)
            n = sum(len(v) for v in out["sections"].values())
            nk = sum(1 for v in out["sections"].values() for r in v if r["citations"] == [K])
            print(f"{slug}: {n} items ({nk} K), {len(out['pimp_questions'])} pimp, {len(out['must_know'])} must, "
                  f"{len(out['suspect_claims'])} suspect, out {msg.usage.output_tokens}, ${out['meta']['usd']:.3f}")
        b["collected"], b["actual"] = True, round(actual, 3)
    _save_batches(rows)
    print(f"fleet spend ${ledger().data['usd']:.3f} of ${CAP:.2f}")


def cmd_list(cases):
    for c in cases:
        has3 = (OUT / c["slug"] / "v3" / "draft.json").exists()
        has4 = (vdir(c["slug"]) / "draft.json").exists()
        print(f"{c['slug']:45} {c['population']:10} v3={'y' if has3 else '-'} v4={'y' if has4 else '-'}")
    print(len(cases))


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "collect":
        return cmd_collect()
    cmds = {"list": cmd_list, "prep": cmd_prep, "pull": cmd_pull, "evidence": cmd_evidence,
            "estimate": cmd_estimate, "submit": cmd_submit}
    if cmd not in cmds:
        raise SystemExit(__doc__)
    cmds[cmd](pick(all_cases(), args))


if __name__ == "__main__":
    main()
