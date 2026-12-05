"""Stage 5: side-by-side grading page (today vs. draft) for the clinician.

Writes pilot_out/review.html (local only: it embeds licensed source excerpts).

    python -m scripts.pilot_new_case.render
"""
from __future__ import annotations

import html
import json

from scripts.pilot_new_case.common import CASES, OUT
from scripts.pilot_new_case.generate import SECTIONS
from scripts.pilot_new_case.verify import items_of

TITLES = dict(SECTIONS)
LABELS = {"indications": "Indications", "setup_positioning": "Setup & positioning", "approach": "Approach",
          "key_steps": "Key steps", "structures_at_risk": "Structures at risk",
          "implants_and_fixation": "Implants & fixation", "checkpoints": "Intra-op checks",
          "pitfalls": "Pitfalls", "postop": "Post-op"}
e = html.escape


def chip(cid, ev):
    r = ev.get(cid)
    if not r:
        return f'<span class="chip bad">{e(cid)}</span>'
    tip = f"{r['source']} — {r['title']} ({r['locator']})\n\n{r['text'][:900]}"
    kind = cid[0]
    return f'<span class="chip k{kind}" title="{e(tip)}">{e(cid)}</span>'


def line(text, cites, verdict, ev):
    v = verdict or {}
    cls = "" if v.get("verdict") == "supported" else " partial"
    flag = "" if not cls else f'<div class="flag">Check: {e(v.get("problem") or v.get("verdict", ""))}</div>'
    chips = "".join(chip(c, ev) for c in cites)
    return f'<li class="item{cls}"><div>{e(text)} {chips}</div>{flag}</li>'


def case_block(case):
    slug = case["slug"]
    d = OUT / slug
    pack, draft = json.loads((d / "evidence.json").read_text()), json.loads((d / "draft.json").read_text())
    ver, today = json.loads((d / "verification.json").read_text()), json.loads((d / "today.json").read_text())
    ev = {r["evidence_id"]: r for r in pack["evidence"]}
    lines = {k: (t, c) for k, t, c in items_of(draft)}
    n_total = len(lines)
    n_ok = sum(1 for k in lines if ver[k]["verdict"] == "supported")

    # Today column
    t_html = [f'<p class="src">{e(today["source"])}</p>']
    for err in today["errors"]:
        t_html.append(f'<div class="err">{e(err)}</div>')
    t_html.append('<div class="miss">No setup, approach, steps, structures at risk, implants, checks or post-op.</div>')
    t_html.append(f'<h4>Pimp questions ({len(today["pimp_questions"])})</h4><ol class="today">')
    for q in today["pimp_questions"]:
        t_html.append(f'<li><b>{e(q["question"] or "")}</b><br>{e(q["answer"] or "")}</li>')
    t_html.append("</ol>")

    # Draft column
    g = [f'<p class="src">Opus 5.5 draft from {len(ev)} excerpts '
         f'({sum(1 for k in ev if k[0]=="R")} ROCK, {sum(1 for k in ev if k[0]=="M")} Miller\'s, '
         f'{sum(1 for k in ev if k[0]=="Q")} Pocket Pimped, {sum(1 for k in ev if k[0]=="A")} AO approach). '
         f'Checker: {n_ok}/{n_total} lines fully supported; amber = partly supported.</p>']
    for sec, rows in draft["sections"].items():
        g.append(f'<h4>{e(LABELS[sec])}</h4>')
        if not rows:
            g.append('<p class="empty">Nothing in the evidence; listed under gaps.</p>')
            continue
        g.append("<ul>")
        for i, it in enumerate(rows):
            g.append(line(it["text"], it["citations"], ver.get(f"{sec}.{i}"), ev))
        g.append("</ul>")
    g.append(f'<h4>Pimp questions ({len(draft["pimp_questions"])})</h4><ol>')
    for i, q in enumerate(draft["pimp_questions"]):
        v = ver.get(f"pimp.{i}", {})
        cls = "" if v.get("verdict") == "supported" else " partial"
        flag = "" if not cls else f'<div class="flag">Check: {e(v.get("problem") or "")}</div>'
        g.append(f'<li class="item{cls}"><b>{e(q["question"])}</b><br>{e(q["answer"])} '
                 f'{"".join(chip(c, ev) for c in q["citations"])}{flag}</li>')
    g.append("</ol><h4>Gaps the evidence did not cover</h4><ul class='gaps'>")
    g += [f"<li>{e(x)}</li>" for x in draft["gaps"]]
    g.append("</ul>")

    form = f"""
    <div class="grade" data-slug="{slug}">
      <h4>Your grade</h4>
      <label>Clinically wrong statements in the draft (count)
        <input type="number" min="0" name="wrong_count"></label>
      <label>Which ones (paste the line or describe)<textarea name="wrong_lines" rows="2"></textarea></label>
      <label>Missing must-knows<textarea name="missing" rows="2"></textarea></label>
      <label>Would you use the draft the night before?
        <select name="would_use"><option value="">choose</option><option>yes</option>
        <option>with small edits</option><option>no</option></select></label>
      <label>Better than today's output?
        <select name="better"><option value="">choose</option><option>yes</option><option>no</option></select></label>
    </div>"""
    return f"""
  <section class="case" id="{slug}">
    <h2>{e(case['prompt'])}</h2>
    <div class="cols"><div class="col today-col"><h3>Today (live)</h3>{''.join(t_html)}</div>
    <div class="col draft-col"><h3>Draft (pilot)</h3>{''.join(g)}</div></div>
    {form}
  </section>"""


CSS = """
:root{--bg:#fbfaf8;--fg:#1d1d1f;--mut:#6b6b70;--line:#e6e3de;--amber:#fff4d6;--amberb:#e0b44a;--red:#fdecea}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,sans-serif}
main{max-width:1280px;margin:0 auto;padding:32px 24px 80px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:21px;margin:0 0 14px}h3{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:0 0 10px}
h4{font-size:14px;margin:18px 0 6px}
.intro{color:var(--mut);max-width:820px}.rule{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:16px 0 28px;max-width:820px}
nav a{margin-right:14px;color:#2a5bd7;text-decoration:none;font-size:14px}
.case{background:#fff;border:1px solid var(--line);border-radius:14px;padding:22px;margin:26px 0}
.cols{display:grid;grid-template-columns:minmax(260px,1fr) 2fr;gap:24px}
.col{min-width:0}.today-col{border-right:1px solid var(--line);padding-right:20px}
.src{font-size:12.5px;color:var(--mut);margin:0 0 8px}.err{background:var(--red);padding:6px 10px;border-radius:6px;font-size:13.5px;margin:6px 0}
.miss{font-size:13px;color:var(--mut);margin:6px 0}
ol,ul{padding-left:20px;margin:4px 0}li{margin:4px 0}.today li{font-size:13.5px}
.item.partial{background:var(--amber);border-left:3px solid var(--amberb);padding:3px 8px;border-radius:4px;list-style-position:inside;margin-left:-20px}
.flag{font-size:12px;color:#7a5a00;margin-top:2px}
.chip{display:inline-block;font-size:11px;padding:0 5px;border-radius:4px;margin-left:3px;background:#eef1f6;color:#3b4a66;cursor:help;vertical-align:1px}
.chip.kR{background:#e7f0ff}.chip.kM{background:#efe9ff}.chip.kQ{background:#e8f6ee}.chip.kA{background:#fdeee0}.chip.bad{background:var(--red)}
.empty{font-size:13px;color:var(--mut);font-style:italic}.gaps li{font-size:13.5px;color:#55555a}
.grade{margin-top:20px;border-top:1px dashed var(--line);padding-top:12px;display:grid;grid-template-columns:1fr 1fr;gap:10px 20px}
.grade h4{grid-column:1/-1;margin:0}.grade label{display:flex;flex-direction:column;font-size:13px;color:var(--mut);gap:4px}
.grade input,.grade textarea,.grade select{font:inherit;color:var(--fg);padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:#fff}
.bar{position:sticky;bottom:0;background:var(--bg);border-top:1px solid var(--line);padding:12px 24px;display:flex;gap:12px;align-items:center;justify-content:center}
button{font:inherit;padding:8px 16px;border-radius:8px;border:1px solid #2a5bd7;background:#2a5bd7;color:#fff;cursor:pointer}
#status{font-size:13px;color:var(--mut)}
@media (max-width:900px){.cols{grid-template-columns:1fr}.today-col{border-right:0;padding-right:0}.grade{grid-template-columns:1fr}}
"""

JS = """
const KEY='caseprep-pilot-grades-v1';
const saved=JSON.parse(localStorage.getItem(KEY)||'{}');
document.querySelectorAll('.grade').forEach(g=>{const s=g.dataset.slug;const v=saved[s]||{};
 g.querySelectorAll('[name]').forEach(el=>{if(v[el.name]!==undefined)el.value=v[el.name];
  el.addEventListener('input',()=>{const all=JSON.parse(localStorage.getItem(KEY)||'{}');all[s]=all[s]||{};all[s][el.name]=el.value;localStorage.setItem(KEY,JSON.stringify(all));});});});
document.getElementById('copy').onclick=async()=>{const t=JSON.stringify(JSON.parse(localStorage.getItem(KEY)||'{}'),null,1);
 try{await navigator.clipboard.writeText(t);document.getElementById('status').textContent='Copied. Paste it back to Claude.';}
 catch(e){prompt('Copy your grades:',t);}};
"""


def main():
    spend = json.loads((OUT / "spend.json").read_text())["usd"]
    blocks = "".join(case_block(c) for c in CASES)
    nav = "".join(f'<a href="#{c["slug"]}">{e(c["prompt"])}</a>' for c in CASES)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>CasePrep new-case pilot</title>
<style>{CSS}</style></head><body><main>
<h1>CasePrep new-case pilot: today vs. draft</h1>
<p class="intro">Five procedures that get no packet content today. Each draft was written by Opus 5.5 only from
source excerpts (ROCK, Miller's, Pocket Pimped, AO approach paraphrases), then every line was checked against
the excerpts it cites by Haiku 5.5. Hover a citation chip to read the excerpt. Orthobullets claims were not
used (no database access in this run). Total API spend: ${spend:.2f}.</p>
<div class="rule"><b>Stop rule:</b> if any draft has more than 1 clinically wrong statement, or you would not use
3 of the 5, we stop AI drafting and author packets by hand instead.</div>
<nav>{nav}</nav>{blocks}</main>
<div class="bar"><button id="copy">Copy my grades</button><span id="status">Grades save in this browser as you type.</span></div>
<script>{JS}</script></body></html>"""
    (OUT / "review.html").write_text(page)
    print("wrote", OUT / "review.html")


if __name__ == "__main__":
    main()
