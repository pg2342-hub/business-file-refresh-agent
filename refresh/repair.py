"""Repairers: given a page's accessibility tree and what a step is for, name the control to use.

ClaudeRepair     asks Claude, and is what runs live
RecordedRepair   replays the answers a live run recorded, so CI needs no API key
"""

from __future__ import annotations

import json
import os

REPAIR_MODEL = os.environ.get("REPAIR_MODEL", "claude-opus-5-5")
REPAIR_EFFORT = os.environ.get("REPAIR_EFFORT", "low")
PRICES = {"claude-opus-5-5": (4.0 / 1e6, 20.0 / 1e6)}  # USD per token, list price

TOOL = {
    "name": "use_controls",
    "description": "Name the control or controls to activate, in order, to reach the goal. Use roles and names exactly as the snapshot shows them.",
    "strict": True,
    "input_schema": {"type": "object", "additionalProperties": False, "properties": {"steps": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "properties": {"role": {"type": "string", "enum": ["button", "link", "textbox", "tab"]},
                                         "name": {"type": "string"}}, "required": ["role", "name"]}}},
        "required": ["steps"]},
}

SYSTEM = """You fix a browser automation step that broke after a web application changed its layout.
You get the page's accessibility tree (YAML, as Playwright prints it) and the goal of the step.
Pick the control that achieves the goal and give its role and accessible name exactly as written in the tree, without the [ref] part.
If the control is only reachable after one other click on this page, give both, in order. Never pick a control that saves, submits a memo or signs out. Answer by calling use_controls once."""


class ClaudeRepair:
    def __init__(self, client=None, model: str = REPAIR_MODEL):
        import anthropic

        self.client = client or anthropic.Anthropic()
        self.model = model
        self.log: list[dict] = []

    def find(self, snapshot: str, goal: str):
        msg = self.client.beta.messages.create(
            model=self.model, max_tokens=4000, system=SYSTEM, tools=[TOOL],
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", output_config={"effort": REPAIR_EFFORT},
            messages=[{"role": "user", "content": f"Goal: {goal}\n\nAccessibility tree:\n{snapshot[:12000]}"}],
        )
        if msg.stop_reason == "refusal":
            return [], 0.0
        pin, pout = PRICES.get(self.model, PRICES["claude-opus-5-5"])
        cost = round(msg.usage.input_tokens * pin + msg.usage.output_tokens * pout, 5)
        use = next((b for b in msg.content if b.type == "tool_use"), None)
        chain = [(s["role"], s["name"]) for s in (use.input.get("steps", []) if use else [])]
        self.log.append({"goal": goal, "chain": chain, "cost_usd": cost, "model": msg.model})
        return chain, cost


class RecordedRepair:
    """Answers each goal the way the recorded live run did."""

    def __init__(self, log: list[dict]):
        self.by_goal = {}
        for r in log:
            self.by_goal.setdefault(r["goal"], (r["chain"], r["cost_usd"]))

    def find(self, snapshot: str, goal: str):
        chain, cost = self.by_goal.get(goal, ([], 0.0))
        return [tuple(x) for x in chain], cost


def dump(log: list[dict]) -> str:
    return json.dumps(log, indent=1)
