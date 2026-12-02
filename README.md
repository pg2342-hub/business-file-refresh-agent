# business-file-refresh-agent

A browser agent that refreshes business-customer due diligence files inside a legacy case portal. It reads the documents, checks public registries and sanctions lists, cites every claim, and has to pass a go-live gate in CI.

Demo: [pranavgudise.dev/business-file-refresh-agent](https://pranavgudise.dev/business-file-refresh-agent/)

## What it does

A bank keeps its business customers' due diligence files in a case system that has no API. Every file needs a periodic refresh: is the company still in good standing, who owns it now, is anyone on it sanctioned, does its wire activity match what it said it would do, and is it quietly moving money for a foreign bank. This repo does that refresh in shadow mode, so nothing it decides changes a file.

It runs in two parts.

1. **The connector** (`refresh/connector.py`) drives the case portal with Playwright the way an analyst would: log in, find the file, open the profile, every attachment and every page of wires, then search the state business registry. Each step names its goal and checks that it got there. When the vendor renames or moves a control, Claude reads the page's accessibility tree and names the new control. That repair is saved and reused on later files, and a saved repair that stops reaching its goal is not trusted again.
2. **The judgment step** (`refresh/investigator.py`) gives Claude the bank's written procedure and five tools (open the file, read a document, search the registry, screen a name against the OFAC SDN list, look up a bank's GLEIF record). It proposes an outcome (complete, request information, enhanced due diligence, or escalate), the customer requests, a foreign-institution determination, and a memo in which every sentence cites the records it used.

Code then decides what stands (`refresh/guard.py`):

- A memo sentence that cites an id no tool returned sends the file to an analyst instead of closing it. The check confirms the cited record was read, not that it supports the sentence; that is what the analysts' blind memo review is for.
- A sanctions hit where the name and the country both agree forces escalation, whatever Claude proposed. The guard only screens parties whose names the session actually read from the portal.
- A file the agent never managed to open is reported as not completed, never as complete.

`scripts/compile_sop.py` turns the written procedure into agent steps a reviewer can audit and lists every place the procedure is silent or ambiguous, with the conservative default the agent uses until a compliance officer answers.

## Results

One recorded live run per layout, on 30 invented customer files with an answer key: 10 complete, 8 request information, 6 enhanced due diligence, 6 escalate. The gate (`gate.yml`) needs 28 of 30 files passing every check on every run and zero missed escalations or enhanced due diligence referrals. The three runs replay recorded live runs on three portal layouts: the original, a vendor rename, and the rename plus a session-timeout page, folded attachments and paginated wires.

| | Files read on layout v1 / v2 / v3 | Files passing all checks | Missed escalations | Verdict |
|---|---|---|---|---|
| Fixed selectors, no repair | 30 / 0 / 0 | n/a | n/a | the bot stops at the login button after the rename |
| Rules checklist on the same records | n/a | 14 of 30 (22 right outcomes) | 1 | NO-GO |
| Claude, with repair and guardrails | 30 / 30 / 30 | 30 of 30 on every layout | 0 | GO |

With repair on, Claude fixed 7 broken steps on the renamed portal and 10 on the third layout, once each, for $0.10 in all; every later file reused the saved answer. The judgment step cost about $0.16 per file at list price, with a median of 32 seconds. The guardrails had nothing to override in these runs: every memo citation held and no proposal contradicted a sanctions hit. Before the runs, `compile_sop.py` turned the procedure into 10 agent steps and 20 open questions for a compliance officer (`procedures/agent_steps.json`).

The rules checklist sends every foreign bank to enhanced due diligence, escalates on any name that scores against the SDN list, and never reads the customer letter that explains a jump in volume. Its critical miss is CUS-2124, a small bakery wiring $6.8M to electronics traders in Dubai: no name scores against the SDN list, so the checklist sends it to enhanced due diligence instead of escalating.

## Run it

```
pip install -r requirements.txt && playwright install chromium
pytest -q                                              # 9 tests, no API key
python scripts/pull_files.py --layout v2 --repair none # watch the fixed bot fail
golive run golive.yml --agent agent:rules_agent --out reports/rules      # the rules baseline
golive run golive.yml --agent agent:claude_replay --out reports/claude  # grade the recorded Claude runs, no key needed
```

Replay grading maps the first, second and third golive run to layouts v1, v2 and v3 in order, so grade with `runs: 3` and no retries. Latency in `reports/*/results.json` is replay time; the live times are in `runs/claude/run_*.jsonl` under `usage`.

Live runs need `ANTHROPIC_API_KEY` and run in the `claude.yml` workflow: compile the procedure, pull every file through the browser on each layout with repair on, run the judgment step in parallel, grade, and commit the recordings.

## Data

Real and public:

- The OFAC SDN list (`data/ofac/`, fetched 2026-11-24 from the Treasury's published files).
- GLEIF legal entity records for six real banks, looked up by BIC (`data/gleif/`).

Invented:

- The bank, its procedure, its case portal, and all 30 customers, owners, documents and wires (`scripts/make_bank.py`). Where a file names an SDN party, the name comes from the real list so the screen has something real to find. One owner deliberately shares a name with an SDN entry but has a different country and birth year, and a correct screen clears her.

No customer data from any real bank is used.
