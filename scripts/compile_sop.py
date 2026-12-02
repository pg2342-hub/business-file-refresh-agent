"""Turn the bank's written procedure into agent steps, and list what a compliance officer must settle.

    ANTHROPIC_API_KEY=... python scripts/compile_sop.py

Reads procedures/cdd_refresh_sop.md and writes procedures/agent_steps.json:
  steps      one entry per step: what the agent does, which tools, what evidence it needs,
             and the decision rule in words a reviewer can check
  questions  places where the procedure is ambiguous or silent, each with the step it affects,
             why it matters, and the default the agent uses until someone answers
The judgment step reads the compiled steps next to the procedure itself.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic  # noqa: E402

from refresh.session import TOOL_SPECS  # noqa: E402

TOOL = {
    "name": "write_agent_steps",
    "description": "Write the compiled steps and the open questions.",
    "strict": True,
    "input_schema": {
        "type": "object", "additionalProperties": False,
        "properties": {
            "steps": {"type": "array", "items": {"type": "object", "additionalProperties": False, "properties": {
                "id": {"type": "string"}, "does": {"type": "string"}, "tools": {"type": "array", "items": {"type": "string"}},
                "evidence": {"type": "array", "items": {"type": "string"}}, "decision_rule": {"type": "string"}},
                "required": ["id", "does", "tools", "evidence", "decision_rule"]}},
            "questions": {"type": "array", "items": {"type": "object", "additionalProperties": False, "properties": {
                "step": {"type": "string"}, "question": {"type": "string"}, "why_it_matters": {"type": "string"}, "default_until_answered": {"type": "string"}},
                "required": ["step", "question", "why_it_matters", "default_until_answered"]}},
        },
        "required": ["steps", "questions"],
    },
}

SYSTEM = """You turn a bank's written due diligence procedure into steps an agent can follow and a reviewer can audit.
Keep the procedure's meaning exactly; do not add rules it does not state. Each step names the tools it uses (from the list given), the records it needs, and its decision rule in one or two plain sentences.
Then list every place where the procedure is ambiguous or silent and an agent could reasonably go two ways. For each, say which step, the question for the compliance officer, why it matters, and the conservative default the agent should use until it is answered.
Answer by calling write_agent_steps once."""


def main() -> None:
    sop = (ROOT / "procedures" / "cdd_refresh_sop.md").read_text(encoding="utf-8")
    tools = "\n".join(f"- {t['name']}: {t['description']}" for t in TOOL_SPECS)
    client = anthropic.Anthropic()
    msg = client.beta.messages.create(
        model="claude-opus-5-5", max_tokens=16000, system=SYSTEM, tools=[TOOL],
        betas=["server-side-fallback-2026-07-01"], fallbacks="default", output_config={"effort": "high"},
        messages=[{"role": "user", "content": f"Tools the agent has:\n{tools}\n\nProcedure:\n{sop}"}],
    )
    use = next(b for b in msg.content if b.type == "tool_use")
    out = dict(use.input)
    out["compiled_by"] = msg.model
    out["cost_usd"] = round(msg.usage.input_tokens * 4e-6 + msg.usage.output_tokens * 20e-6, 4)
    (ROOT / "procedures" / "agent_steps.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out['steps'])} steps, {len(out['questions'])} open questions, ${out['cost_usd']}")


if __name__ == "__main__":
    main()
