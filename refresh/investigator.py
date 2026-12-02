"""The judgment step: Claude works one file with the tools and proposes the refresh outcome.

It follows the bank's procedure (procedures/cdd_refresh_sop.md) as compiled into agent steps
(procedures/agent_steps.json, see scripts/compile_sop.py). refresh.guard then decides what stands.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .guard import ALL_REASONS, OUTCOMES
from .session import TOOL_SPECS, Session

MODEL = os.environ.get("REFRESH_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("REFRESH_EFFORT", "medium")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6  # USD per token, list price
MAX_TURNS = 16
PROC = Path(__file__).resolve().parent.parent / "procedures"


def _procedure() -> str:
    sop = (PROC / "cdd_refresh_sop.md").read_text(encoding="utf-8")
    steps = PROC / "agent_steps.json"
    if steps.exists():
        compiled = json.loads(steps.read_text(encoding="utf-8"))
        sop += "\n\n## The same procedure as agent steps\n" + json.dumps(compiled["steps"], indent=1)
    return sop


SUBMIT = {
    "name": "submit_refresh",
    "description": "Submit the refreshed file once the review is done. Call it exactly once.",
    "input_schema": {
        "type": "object",
        "properties": {
            "outcome": {"type": "string", "enum": OUTCOMES},
            "reasons": {"type": "array", "items": {"type": "string", "enum": ALL_REASONS}},
            "risk_rating": {"type": "string", "enum": ["low", "medium", "high"]},
            "nature_of_business": {"type": "string", "description": "One or two sentences on what the business actually does, from the documents."},
            "requests": {"type": "array", "items": {"type": "string"}, "description": "For rfi: each item the customer must provide. Empty otherwise."},
            "foreign_fi": {"type": "object", "properties": {
                "serves_foreign_fi": {"type": "boolean"},
                "institutions": {"type": "array", "items": {"type": "string"}},
                "basis": {"type": "string"}}, "required": ["serves_foreign_fi", "institutions", "basis"]},
            "memo": {"type": "array", "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "cites": {"type": "array", "items": {"type": "string"}}}, "required": ["text", "cites"]}},
        },
        "required": ["outcome", "reasons", "risk_rating", "nature_of_business", "requests", "foreign_fi", "memo"],
    },
}


def system_prompt() -> str:
    return f"""You are a due diligence analyst at a bank, refreshing business customer files on its payment-processing line.
Work the file you are given with the tools, following the procedure below, then call submit_refresh once.
Ids in tool results (PRF-, DOC-, WIR-, REG-, SDN-, LEI-) are what you cite. Cite only ids a tool returned to you.
Read every document in the file before deciding. Screen every owner, every registry officer, and every wire counterparty.
This runs in shadow mode: nothing you submit changes the customer's file.

{_procedure()}"""


def investigate(session: Session, client=None) -> tuple[dict, dict]:
    import anthropic

    client = client or anthropic.Anthropic()
    system = system_prompt()
    messages = [{"role": "user", "content": f"Customer file to refresh: {session.customer_id}"}]
    usage = {"model": MODEL, "input_tokens": 0, "output_tokens": 0, "turns": 0}
    t0 = time.time()
    proposal = None
    for _ in range(MAX_TURNS):
        msg = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=system, tools=[*TOOL_SPECS, SUBMIT],
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": EFFORT}, messages=messages,
        )
        usage["turns"] += 1
        usage["model"] = msg.model
        usage["input_tokens"] += msg.usage.input_tokens
        usage["output_tokens"] += msg.usage.output_tokens
        if msg.stop_reason == "refusal":
            raise RuntimeError("model declined the request")
        messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in msg.content]})
        uses = [b for b in msg.content if b.type == "tool_use"]
        if not uses:
            messages.append({"role": "user", "content": "Call submit_refresh with your decision."})
            continue
        results = []
        for u in uses:
            if u.name == "submit_refresh":
                proposal = dict(u.input)
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": "received"})
            else:
                out = session.call(u.name, dict(u.input))
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": json.dumps(out, ensure_ascii=False)})
        if proposal is not None:
            break
        messages.append({"role": "user", "content": results})
    usage["latency_s"] = round(time.time() - t0, 2)
    usage["cost_usd"] = round(usage["input_tokens"] * PRICE_IN + usage["output_tokens"] * PRICE_OUT, 5)
    if proposal is None:
        proposal = {"outcome": None, "reasons": [], "memo": []}
    return proposal, usage
