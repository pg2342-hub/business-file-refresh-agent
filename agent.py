"""Agents graded by golive-gate. Each takes one customer file and returns the outcome that
stands after the guardrails.

rules_agent    a checklist over the same records (no browser, no model)
claude_replay  the recorded live runs in runs/claude, re-checked by the same guardrails in CI.
               Run k replays the live run on portal layout v{k}: v1 as written, v2 after a vendor
               update, v3 with a timeout page, folded attachments and paged wires.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from golive_gate.runner import Response

from refresh.baselines import rules
from refresh.guard import finalize
from refresh.session import DataReader, RecordedReader, Session

RUNS = Path(__file__).resolve().parent / "runs" / "claude"
LAYOUTS = {1: "v1", 2: "v2", 3: "v3"}


def rules_agent(case_input: dict) -> dict:
    s = Session(case_input["id"], DataReader())
    return finalize(rules(s), s)


_calls: dict[str, int] = defaultdict(int)


def _recorded(layout: str) -> dict:
    path = RUNS / f"run_{layout}.jsonl"
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def replay_session(rec: dict) -> Session:
    """Re-run the recorded tool calls so the guardrails see exactly what the agent saw."""
    s = Session(rec["id"], RecordedReader(rec.get("calls", [])))
    for c in rec.get("calls", []):
        s.call(c["tool"], c["args"])
    return s


def claude_replay(case_input: dict):
    _calls[case_input["id"]] += 1
    layout = LAYOUTS[_calls[case_input["id"]]]
    rec = _recorded(layout)[case_input["id"]]
    s = replay_session(rec)
    out = finalize(rec["proposal"], s)
    out["layout"] = layout
    out["usage"] = {k: v for k, v in rec["usage"].items()}
    out["usage"]["tool_calls"] = len(rec.get("calls", []))
    return Response(output=out, cost_usd=rec["usage"].get("cost_usd", 0.0))
