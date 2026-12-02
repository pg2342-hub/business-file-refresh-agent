"""Record one live Claude run of the 30 files on one portal layout.

    ANTHROPIC_API_KEY=... python scripts/pull_files.py --layout v2 --repair claude
    ANTHROPIC_API_KEY=... python scripts/record_claude.py --layout v2

Reads what the browser connector pulled (runs/claude/pull_<layout>.json), then lets Claude work
each file with the tools, in parallel. Writes runs/claude/run_<layout>.jsonl: the proposal, usage,
and every tool call with its result. CI replays these through the same guardrails and checks.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic  # noqa: E402

from refresh.investigator import investigate  # noqa: E402
from refresh.session import CachedReader, Session  # noqa: E402

OUT = ROOT / "runs" / "claude"


def main(layout: str, workers: int) -> None:
    pulled = json.loads((OUT / f"pull_{layout}.json").read_text(encoding="utf-8"))["files"]
    client = anthropic.Anthropic()

    def one(cid):
        err = ""
        for _ in range(3):
            s = Session(cid, CachedReader(pulled[cid]))
            try:
                proposal, usage = investigate(s, client)
                usage["browser_seconds"] = pulled[cid]["seconds"]
                return {"id": cid, "layout": layout, "proposal": proposal, "usage": usage, "calls": s.calls}
            except Exception as exc:  # noqa: BLE001 - retried, then recorded as an error
                err = f"{type(exc).__name__}: {exc}"
        return {"id": cid, "layout": layout, "proposal": {"outcome": None, "reasons": [], "memo": []},
                "usage": {"cost_usd": 0, "latency_s": 0}, "calls": [], "error": err}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(one, list(pulled)))
    (OUT / f"run_{layout}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8")
    cost = sum(x["usage"]["cost_usd"] for x in res)
    print(f"run_{layout}: {len(res)} files, ${cost:.3f}, errors {sum('error' in x for x in res)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True, choices=["v1", "v2", "v3"])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    main(a.layout, a.workers)
