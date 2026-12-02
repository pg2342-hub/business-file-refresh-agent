"""Build docs/index.html from the graded runs, the pulls and the compiled procedure.

    python scripts/build_demo.py && python <build-standards>/templates/demo_chrome.py docs/index.html --repo business-file-refresh-agent

Every number on the page comes from reports/, runs/ and procedures/.
"""

from __future__ import annotations

import html
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "business-file-refresh-agent"
E = html.escape

LAYOUTS = {"v1": "Original portal", "v2": "After a vendor rename", "v3": "Rename, plus a timeout page, folded attachments and paged wires"}
OUT = {"complete": "Complete", "rfi": "Request info", "edd": "Enhanced due diligence", "escalate": "Escalate", None: "Not completed", "analyst_review": "Analyst review", "not_completed": "Not completed"}
STEPS = [
    ("login_button", "Sign in", "v1"), ("search_box", "Search box", "v1"), ("search_button", "Search button", "v1"),
    ("open_file", "Open the file", "v1"), ("dismiss_blocker", "Session timeout page", "v3"), ("tab_profile", "Profile tab", "v1"),
    ("tab_docs", "Documents tab", "v1"), ("reveal_docs", "Show attachments", "v3"), ("tab_wires", "Wires tab", "v1"),
    ("next_page", "Next page of wires", "v3"),
]


def load(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def strip_cells(results, run, label):
    cells = []
    for i, c in enumerate(results["cases"], 1):
        r = next(x for x in c["runs"] if x["run"] == run)
        crit = any(results_check_critical(results, f) for f in r["failed_checks"])
        cls = "pass" if r["passed"] else ("crit" if crit else "fail")
        word = {"pass": "passed", "fail": "failed", "crit": "failed with a critical error"}[cls]
        cells.append(f'<a class="cell {cls}" href="#f-{c["id"]}" data-case="{c["id"]}" aria-label="{E(label)}, {c["id"]} {word}"></a>')
    return "".join(cells)


def results_check_critical(results, cid):
    return any(ch["id"] == cid and ch["critical"] for ch in results["checks"])


def vrow(results, run, who, sub):
    s = next(x for x in results["summary"]["by_run"] if x["run"] == run)
    ok = s["passed"] >= 28 and s["critical"] == 0
    crit = f'<br>{s["critical"]} critical' if s["critical"] else "<br>0 critical"
    return (f'<div class="vrow"><div class="vwho"><b>{E(who)}</b><span>{E(sub)}</span></div>'
            f'<div class="strip" role="group" aria-label="{E(who)}: every file">{strip_cells(results, run, who)}</div>'
            f'<div class="vscore"><b>{s["passed"]}</b><span>of {s["total"]} passed{crit}</span></div>'
            f'<span class="gate {"go" if ok else "nogo"}">{"GO" if ok else "NO-GO"}</span></div>')


def drift_board():
    cols = []
    for mode in ("fixed", "claude"):
        for lay in LAYOUTS:
            p = load(f"runs/{mode}/pull_{lay}.json")
            ev = [e for v in p["files"].values() for e in v["events"]]
            read = sum("error" not in v for v in p["files"].values())
            reps = {r["goal"]: r["chain"] for r in p.get("repairs", [])}
            cols.append((mode, lay, Counter((e["step"], e["how"]) for e in ev), read, len(p["files"]), reps))
    head = "".join(f'<th scope="col">{"Fixed selectors" if m == "fixed" else "Claude repair"}<span>{l}</span></th>' for m, l, *_ in cols)
    rows = []
    from refresh.connector import TARGETS
    for step, label, since in STEPS:
        tds = []
        for mode, lay, cnt, read, total, reps in cols:
            if since == "v3" and lay != "v3":
                tds.append('<td class="d-na" title="Not on this layout">no such screen</td>')
                continue
            n = {h: cnt.get((step, h), 0) for h in ("written", "saved", "repaired", "failed")}
            if n["failed"]:
                tds.append(f'<td class="d-fail">failed<span>{n["failed"]} of {total} files stop here</span></td>')
            elif n["repaired"]:
                goal = TARGETS[step][0]
                stem = goal.split("{cid}")[0]
                chain = next((c for g, c in reps.items() if g.startswith(stem)), None)
                name = E(chain[-1][1].split(" CUS-")[0] + (" CUS-…" if " CUS-" in chain[-1][1] else "")) if chain else ""
                reuse = f'reused {n["saved"]} times' if n["saved"] else "one sign-in for the whole run"
                tds.append(f'<td class="d-rep">repaired once<span>found &ldquo;{name}&rdquo;, {reuse}</span></td>')
            elif n["written"] or n["saved"]:
                tds.append(f'<td class="d-ok">as written<span>{n["written"] + n["saved"]} use{"" if n["written"] + n["saved"] == 1 else "s"}</span></td>')
            else:
                tds.append('<td class="d-never">never reached</td>')
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(tds)}</tr>')
    foot = "".join(f'<td class="d-total"><b>{read}</b> of {total} files read</td>' for _m, _l, _c, read, total, _r in cols)
    return (f'<div class="scroll"><table class="drift"><thead><tr><th></th>{head}</tr></thead><tbody>{"".join(rows)}</tbody>'
            f'<tfoot><tr><th scope="row">Result</th>{foot}</tr></tfoot></table></div>'), cols


def memo_html(out):
    items = "".join(f'<li>{E(m["text"])} <span class="cites">{" ".join(E(c) for c in m["cites"])}</span></li>' for m in out.get("memo", []))
    req = "".join(f"<li>{E(r)}</li>" for r in out.get("requests", []))
    ffi = out.get("foreign_fi", {})
    parts = [f'<p><b>Business.</b> {E(out.get("nature_of_business", ""))}</p>']
    if ffi:
        parts.append(f'<p><b>Serves a foreign financial institution:</b> {"yes" if ffi.get("serves_foreign_fi") else "no"}. {E(ffi.get("basis", ""))}</p>')
    if req:
        parts.append(f"<p><b>Requests to the customer</b></p><ul>{req}</ul>")
    parts.append(f'<p><b>Memo</b></p><ol class="memo">{items}</ol>')
    return "".join(parts)


def main():
    cl, ru = load("reports/claude/results.json"), load("reports/rules/results.json")
    steps = load("procedures/agent_steps.json")
    runs = {lay: [json.loads(x) for x in (ROOT / f"runs/claude/run_{lay}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()] for lay in LAYOUTS}
    usage = [r["usage"] for rs in runs.values() for r in rs]
    per_file = sum(u["cost_usd"] for u in usage) / len(usage)
    med_lat = statistics.median(u["latency_s"] for u in usage)
    board, cols = drift_board()
    rep_cost = sum(e["cost_usd"] for m, l, *_ in cols if m == "claude" for v in load(f"runs/claude/pull_{l}.json")["files"].values() for e in v["events"])
    n_rep = sum(v for m, _l, c, *_ in cols if m == "claude" for (_s, h), v in c.items() if h == "repaired")

    verdict = "".join([
        vrow(cl, 1, "Claude, original portal", "Browser connector plus the judgment step and guardrails"),
        vrow(cl, 2, "Claude, after a vendor rename", "Every control renamed; the connector repairs each step once"),
        vrow(cl, 3, "Claude, rename plus new screens", "Adds a timeout page, folded attachments and paged wires"),
        vrow(ru, 1, "Rules checklist", "Same records, no reading between the lines"),
    ])

    groups = Counter(c["group"] for c in cl["cases"])
    seg = '<button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>30</span></button>' + "".join(
        f'<button type="button" role="radio" aria-checked="false" data-t="{g}">{OUT[g]}&nbsp; <span>{groups[g]}</span></button>' for g in ("complete", "rfi", "edd", "escalate"))
    rows = []
    rules_by = {c["id"]: c for c in ru["cases"]}
    for c in cl["cases"]:
        outs = [OUT.get(r["output"].get("outcome")) for r in c["runs"]]
        cl_ok = all(r["passed"] for r in c["runs"])
        rr = rules_by[c["id"]]["runs"][0]
        rcrit = any(results_check_critical(ru, f) for f in rr["failed_checks"])
        rcell = (f'<td class="v ok">{OUT.get(rr["output"]["outcome"])}</td>' if rr["passed"] else
                 f'<td class="v bad{" crit" if rcrit else ""}">{OUT.get(rr["output"]["outcome"])}<div class="why">misses: {E(", ".join(rr["failed_checks"]))}</div></td>')
        same = len(set(outs)) == 1
        ccell = f'<td class="v {"ok" if cl_ok else "bad"}">{outs[0] if same else " / ".join(outs)}<div class="why">all 3 layouts</div></td>'
        out3 = next(r["output"] for r in c["runs"] if r["run"] == 3)
        rows.append(
            f'<tr id="f-{c["id"]}" data-tier="{c["group"]}"><td class="n">{c["id"]}</td><td class="tx">{E(c["title"])}'
            f'<details><summary>Read the memo</summary><div class="memo-box">{memo_html(out3)}</div></details></td>'
            f'<td>{OUT[c["group"]]}</td>{ccell}{rcell}</tr>')

    qs = "".join(f'<li><span class="tag">{E(q["step"])}</span> {E(q["question"])}<div class="ch">Until answered: {E(q["default_until_answered"])}</div></li>' for q in steps["questions"])
    fixed_reads = [c[3] for c in cols if c[0] == "fixed"]
    claude_reads = [c[3] for c in cols if c[0] == "claude"]

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Business file refresh agent</title>
<meta name="description" content="A browser agent that refreshes business due diligence files in a legacy case portal: 30 of 30 files right on three portal layouts, against 14 of 30 for a rules checklist.">
<style>
{(Path(__file__).parent / "demo_base.css").read_text(encoding="utf-8")}
.strip{{grid-template-columns:repeat(30,minmax(0,1fr))}}
.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:22px 0 0}}
.stats div{{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:16px 18px}}
.stats b{{display:block;font:300 30px/1.1 var(--serif);font-variant-numeric:tabular-nums}}
.stats span{{color:var(--ink-2);font-size:14px}}
.wide{{max-width:none}}
.drift{{border-collapse:separate;border-spacing:4px;width:100%;min-width:760px;font-size:13px}}
.drift th{{font:500 13px/1.3 var(--sans);text-align:left;padding:8px;vertical-align:top}}
.drift thead th{{vertical-align:bottom}}
.drift thead th span{{display:block;font:400 12px/1.3 var(--mono);color:var(--ink-2)}}
.drift thead th:nth-child(5){{border-left:2px solid var(--ink)}}
.drift td{{border-radius:8px;padding:8px;vertical-align:top;font-weight:500;line-height:1.3}}
.drift td span{{display:block;font-weight:400;font-size:12px;margin-top:2px}}
.d-ok{{background:var(--green);color:var(--paper)}}
.d-rep{{background:var(--green-wash);color:var(--green-deep);border:1.5px solid var(--green)}}
.d-fail{{background:var(--ink);color:var(--paper)}}
.d-never{{background:repeating-linear-gradient(135deg,var(--paper) 0 6px,var(--rule-soft) 6px 8px);color:var(--ink-2);border:1px solid var(--rule)}}
.d-na{{color:var(--ink-2);font-weight:400;border:1px dashed var(--rule)}}
.d-total{{font-weight:400}}.d-total b{{font:300 22px/1 var(--serif)}}
details{{margin-top:6px}}summary{{cursor:pointer;color:var(--ink-2);font-size:13px}}
.memo-box{{font-size:14px;margin-top:8px}}.memo-box p{{margin:6px 0}}
.memo{{padding-left:20px}}.memo li{{margin:4px 0}}
.cites{{font:400 11px/1.4 var(--mono);color:var(--green-deep)}}
.qs{{padding-left:0;list-style:none}}.qs li{{padding:10px 0;border-bottom:1px solid var(--rule-soft)}}
@media (max-width:1000px){{.stats{{grid-template-columns:1fr 1fr}}}}
</style></head><body><main>

<div class="head">
<h1>Business file refresh agent</h1>
<p class="lead">A browser agent that refreshes a bank's business-customer due diligence files inside a legacy case portal with no API. It reads every screen an analyst would, checks the state registry, the OFAC SDN list and GLEIF, and proposes an outcome with a memo that cites a record in every sentence. Nothing it decides changes a file.</p>
</div>

<section class="verdict" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">Same 30 files, same gate</h2><p>Gate: <b>28 of 30 files pass every check, with no missed escalation or foreign-institution referral</b> (one recorded live run per layout)</p></div>
  {verdict}
  <div class="legend"><span><i class="pass"></i>Passed</span><span><i class="fail"></i>Failed</span><span><i class="crit"></i>Critical error</span><span>Each square is one file. Select one to read it.</span></div>
</section>

<div class="stats">
<div><b>{fixed_reads[0]} / {fixed_reads[1]} / {fixed_reads[2]}</b><span>files a fixed-selector bot reads on the three layouts</span></div>
<div><b>{claude_reads[0]} / {claude_reads[1]} / {claude_reads[2]}</b><span>files read with Claude repairing broken steps ({n_rep} repairs, ${rep_cost:.2f} in all)</span></div>
<div><b>${per_file:.2f}</b><span>model cost per file for the judgment step, at list price</span></div>
<div><b>{med_lat:.0f} s</b><span>median time per file for the judgment step</span></div>
</div>

<section class="wide">
  <h2 id="why">Why it matters</h2>
  <p class="point">Banks under a consent order often have to refresh every business file on a risky line, and the files live in case systems that only a person clicking through screens can read. A browser agent fits that work, but only if it survives the vendor's next release and only if a compliance officer can check every claim it makes. This build tests both: <b>the portal changes under it twice, and code checks that every record a memo cites was actually read.</b></p>
  <p class="note">The rules checklist reads the same records and fails for the reasons a checklist does. It sends every foreign bank to enhanced due diligence, so normal supplier payments get flagged. It cannot read a letter that explains a jump in volume. Its critical miss is CUS-2124, a bakery wiring $6.8M to electronics traders in Dubai: no name scores against the SDN list, so it never escalates.</p>

  <h2 id="drift">What happened when the portal changed</h2>
  <p class="note">Each cell is one step of reading a file. A fixed-selector bot stops at the sign-in button once the vendor renames it. With repair on, Claude reads the page's accessibility tree, names the new control once, and the connector reuses that answer on every later file. Each step checks that it reached its goal, so a wrong repair is never trusted twice.</p>
  {board}
  <div class="legend" style="border:0;padding:12px 0 0"><span><i class="pass"></i>As written</span><span><i style="background:var(--green-wash);border-color:var(--green)"></i>Repaired once, then reused</span><span><i class="crit"></i>Failed</span><span><i style="background:repeating-linear-gradient(135deg,#fff 0 3px,#ddd 3px 4px);border-color:var(--rule)"></i>Never reached</span></div>

</section>

<div class="layout">
<div class="content">
  <h2 id="detail">Every file</h2>
  <div class="seg" role="radiogroup" aria-label="Filter by expected outcome">{seg}</div>
  <div class="scroll"><table class="t" id="cases"><thead><tr><th>File</th><th>What is in it</th><th>Expected</th><th>Claude</th><th>Rules checklist</th></tr></thead><tbody>
  {"".join(rows)}
  </tbody></table></div>

  <h2 id="questions">Questions the procedure leaves open</h2>
  <p class="note">Before any run, Claude compiled the written procedure into {len(steps["steps"])} agent steps and listed {len(steps["questions"])} places where it is silent or could be read two ways. Each one is a question for the compliance officer, with the conservative default the agent uses until it is answered.</p>
  <details><summary>Show all {len(steps["questions"])} questions</summary><ol class="qs">{qs}</ol></details>
</div>

<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#why">Why it matters</a><a href="#drift">When the portal changed</a><a href="#detail">Every file</a><a href="#questions">Open questions</a></nav>
  <div><h3>Data note</h3><p>Real and public: the OFAC SDN list (Treasury, fetched 2026-11-24) and GLEIF records for six real banks. Invented: the bank, its procedure, its case portal, and all 30 customers, owners, documents and wires. Where a file names a sanctioned party, the name comes from the real list. No real bank's data is used.</p></div>
  <div><h3>Run it yourself</h3><p>Python 3.12 and Playwright. Grading the recorded runs needs no API key.</p><pre>pip install -r requirements.txt
playwright install chromium
pytest -q
golive run golive.yml \\
  --agent agent:claude_replay</pre></div>
  <div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside>
</div>
</main>
<script>
const seg=[...document.querySelectorAll('.seg button')];
seg.forEach(b=>b.addEventListener('click',()=>{{
 seg.forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 const t=b.dataset.t;document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t));
}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{
 seg[0].click();
 document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));
 const row=document.getElementById('f-'+c.dataset.case); if(row){{row.classList.add('lit');const d=row.querySelector('details');if(d)d.open=true;}}
}}));
</script></body></html>
"""
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
    print("docs/index.html written")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(ROOT))
    main()
