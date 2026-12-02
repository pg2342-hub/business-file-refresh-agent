"""Pull every customer file through the browser connector, on one portal layout.

    python scripts/pull_files.py --layout v2 --repair claude     # live; needs ANTHROPIC_API_KEY
    python scripts/pull_files.py --layout v2 --repair none       # fixed selectors, no repair

For each file: open it, read the profile, every document and all wire activity, and look the
company up in the state registry. Writes runs/<mode>/pull_<layout>.json with what was read, every
step's outcome (written name worked, saved repair worked, new repair, failed), and timings.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from portal.app import serve  # noqa: E402
from refresh.connector import NotFound, Portal  # noqa: E402
from refresh.session import customers  # noqa: E402


def pull(layout: str, repair) -> dict:
    srv, _ = serve(layout)
    portal = Portal(f"http://127.0.0.1:{srv.server_port}", repair=repair)
    files = {}
    try:
        for cid, c in customers().items():
            t0 = time.time()
            first_event = len(portal.events)
            try:
                f = portal.read_file(cid)
                docs = {d["id"]: portal.read_document(d["id"]) for d in f["documents"]}
                reg = portal.registry_search(c["legal_name"])
                files[cid] = {"file": f, "docs": docs, "registry": reg}
            except (NotFound, Exception) as exc:  # noqa: BLE001 - a failed pull is a result
                files[cid] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
                portal._logged_in = False  # start the next file from the login page
            files[cid]["seconds"] = round(time.time() - t0, 2)
            files[cid]["events"] = [e.__dict__ for e in portal.events[first_event:]]
    finally:
        portal.close()
        srv.shutdown()
    return {"layout": layout, "files": files, "repairs": getattr(repair, "log", [])}


def summary(res: dict) -> dict:
    ok = [v for v in res["files"].values() if "error" not in v]
    ev = [e for v in res["files"].values() for e in v["events"]]
    return {"layout": res["layout"], "files_read": len(ok), "files": len(res["files"]),
            "steps": len(ev), "repaired": sum(e["how"] == "repaired" for e in ev), "saved_used": sum(e["how"] == "saved" for e in ev),
            "failed": sum(e["how"] == "failed" for e in ev), "repair_cost_usd": round(sum(e["cost_usd"] for e in ev), 4),
            "median_seconds": sorted(v["seconds"] for v in ok)[len(ok) // 2] if ok else None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True, choices=["v1", "v2", "v3"])
    ap.add_argument("--repair", default="none", choices=["none", "claude"])
    a = ap.parse_args()
    rep = None
    if a.repair == "claude":
        from refresh.repair import ClaudeRepair

        rep = ClaudeRepair()
    res = pull(a.layout, rep)
    mode = "claude" if rep else "fixed"
    out = ROOT / "runs" / mode
    out.mkdir(parents=True, exist_ok=True)
    (out / f"pull_{a.layout}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary(res)))
