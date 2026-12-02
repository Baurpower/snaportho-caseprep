"""Run real v1.3 CasePrep packets locally and score the Essentials section.

Usage (from the repo root whose code you want to measure; costs real API money):

    ANTHROPIC_API_KEY=... .venv/bin/python scripts/eval_essentials_claude.py \
        --out /tmp/essentials.jsonl [--repeats 1] [--label new]

Per packet it records Essentials status, whether the brief passed the
verifier (vs. the evidence-excerpt fallback), fallback reason, attempts,
latency, and whether query refinement degraded. Score = verified briefs /
packets that reached Essentials.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import time

CASES = [
    "total hip arthroplasty posterior approach",
    "total knee arthroplasty medial parapatellar",
    "distal radius ORIF using approach_wrist_volar_distal_henry",
    "intertrochanteric hip fracture cephalomedullary nail",
    "bimalleolar ankle fracture ORIF",
    "tibial shaft fracture intramedullary nail",
    "retrograde femoral nail for distal femur fracture",
    "arthroscopic rotator cuff repair",
    "ACL reconstruction with bone patellar tendon bone autograft",
    "open carpal tunnel release",
    "clavicle shaft fracture ORIF",
    "proximal humerus fracture ORIF deltopectoral",
]


def parse_sse(body: str):
    events, lines = [], body.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("event: ") and i + 1 < len(lines) and lines[i + 1].startswith("data: "):
            try:
                events.append((line[7:], json.loads(lines[i + 1][6:])))
            except json.JSONDecodeError:
                pass
    return events


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--label", default="run")
    args = parser.parse_args()

    sys.path.insert(0, os.getcwd())
    from dotenv import load_dotenv

    load_dotenv(".env")
    os.environ.setdefault("CASEPREP_CLAUDE_MODEL", "claude-haiku-5-5")
    for flag in ("ENABLE_CASEPREP_WEB_V1_3_STREAM", "ENABLE_CASEPREP_WEB_V1_2_STREAM",
                 "ENABLE_CASEPREP_WEB_V1_1_STREAM", "ENABLE_CASEPREP_WEB_V1_1", "ENABLE_CASEPREP_V2"):
        os.environ[flag] = "true"

    from fastapi.testclient import TestClient

    with contextlib.redirect_stdout(io.StringIO()):
        import main as app_module

    key = os.environ["CASEPREP_INTERNAL_API_KEY"]
    rows = []
    with TestClient(app_module.app) as client, open(args.out, "w") as out:
        for repeat in range(args.repeats):
            for prompt in CASES:
                started = time.time()
                with contextlib.redirect_stdout(io.StringIO()):
                    resp = client.post(
                        "/case-prep/web/v1.3/stream",
                        headers={"x-caseprep-internal-api-key": key},
                        json={"prompt": prompt, "training_level": "PGY-2",
                              "entry_surface": "claude_eval", "client_request_id": f"eval-{repeat}"},
                    )
                events = parse_sse(resp.text)
                done = next((d for e, d in events if e == "done"), {})
                essentials = next((d for e, d in events if e == "section"
                                   and d.get("section_id") == "essentials"), None)
                status = (done.get("pipeline_status") or {}).get("essentials") or {}
                payload = (essentials or {}).get("payload") or {}
                verification = payload.get("verification") or {}
                row = {
                    "label": args.label, "repeat": repeat, "prompt": prompt,
                    "http": resp.status_code, "seconds": round(time.time() - started, 1),
                    "clarification": any(e == "clarification" for e, _ in events),
                    "essentials_status": status.get("status"),
                    "essentials_ms": status.get("duration_ms"),
                    "fallback_reason": status.get("fallback_reason"),
                    "verified": bool(verification.get("passed")),
                    "coverage": verification.get("core_claim_coverage"),
                    "errors": (verification.get("errors") or [])[:5],
                    "refine_degraded": any("Query refinement degraded" in w
                                           for w in done.get("warnings") or []),
                    "critical_portion": (payload.get("critical_portion") or {}).get("name"),
                }
                rows.append(row)
                out.write(json.dumps(row) + "\n")
                out.flush()
                print(f"{row['verified']!s:5} {row['essentials_status']!s:11} "
                      f"{row['fallback_reason']!s:22} {row['essentials_ms']!s:>6}ms  {prompt}")

    reached = [r for r in rows if r["essentials_status"]]
    verified = sum(r["verified"] for r in reached)
    times = sorted(r["essentials_ms"] for r in reached if r["essentials_ms"])
    print(f"\n[{args.label}] verified {verified}/{len(reached)} packets that reached Essentials; "
          f"median {times[len(times) // 2] if times else '-'} ms, max {times[-1] if times else '-'} ms; "
          f"refine degraded {sum(r['refine_degraded'] for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
