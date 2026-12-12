# CasePrep case briefs: pipeline and hand review

Briefs live in `data/caseprep/briefs/generated/<slug>.json` and are served by
`caseprep/services/case_briefs.py`. Only `status: ai_brief` and `status: human_reviewed`
are served. `needs_review` is not served, and the packet falls back to the non-brief path.

## Why brief-v2

The brief-v1 set (89 briefs, Haiku 5.5 for 69 of them) was graded on 2026-12-10
(`docs/caseprep-brief-grades.md`): 12 critical and 126 major issues. The causes, and the fix for each:

| Cause | Fix in brief-v2 |
|---|---|
| Haiku flipped directions in correct evidence (Dupuytren spiral cord, scaphoid humpback, "ulnar tuberosity") | Opus is the default writer; fidelity rules in the prompt |
| Own-knowledge ("K") lines in danger, critical moments and decisions (chevron, HTO fibula, total ankle) | K allowed only in setup, approach and steps; lint flags the rest |
| Wrong or mixed certified evidence (pelvic ring had acetabular content; ilioinguinal femoral-nerve claim) | `evidence_overrides.json`: reviewer drops and corrections, applied on every run |
| Placeholder and checklist lines passed off as evidence; structured payload items cut off mid-JSON | Boilerplate dropped; payload items flattened readably |
| Evidence ids and repr'd dicts in resident-visible text | Lint strips them at generation; the service strips them at load |
| Nothing checked a brief before it was saved | Review pass: grade, apply line fixes, grade again; serve only if clean |

## Generate

```bash
python scripts/briefs/generate.py --slugs tibial_plateau_fracture_orif          # write + review
python scripts/briefs/generate.py --all --batch submit                          # 50% price
python scripts/briefs/generate.py --batch collect
python scripts/briefs/generate.py --all --review-only                           # review after a batch
```

Writing spends under `BRIEFS_CAP_USD` (default $5) and the review under `GRADE_CAP_USD` (default $8),
each with a ledger in `.briefs_work/`. Opus writing is estimated at about $0.32 per brief before the
review, so a full run needs a higher cap. Both scripts read `ANTHROPIC_API_KEY` from
`snaportho-web/.env.local`; `grade.py` also takes `GRADE_ENV_FILE` or a key already in the environment.

The review gate (`grade.status_from_grade`): any critical issue, any high-confidence major issue
or a rework verdict leaves the brief at `needs_review`. The grader's fixes for critical and major issues
(high or medium confidence) are applied mechanically once, then the brief is graded again. Each brief
records its `lint` warnings and a `review` block (open issues, fixes applied and skipped).

## Fix a brief by hand

1. Open `docs/caseprep-brief-grades.md` (or `data/caseprep/briefs/grades/<slug>.json`) for the issue,
   its location (for example `variants[0].critical_moments[1]`) and the suggested fix.
2. Edit that line in `data/caseprep/briefs/generated/<slug>.json`. Keep `cite` arrays as they are.
3. If the error came from the evidence, also add a `replace` or `drop` entry for the slug in
   `data/caseprep/briefs/evidence_overrides.json`, with a `note`, so the next regeneration keeps the fix.
   `tests/test_brief_pipeline.py` fails if an override stops matching its evidence.
4. Mark it reviewed so it is served with a "Brief reviewed by ..." label:

```bash
python scripts/briefs/grade.py --mark-reviewed scaphoid_fracture_orif --by "Dr. Baur"
```

To hold back every brief whose saved grade fails the gate (dry run first):

```bash
python scripts/briefs/grade.py --apply-status
python scripts/briefs/grade.py --apply-status --write
```
