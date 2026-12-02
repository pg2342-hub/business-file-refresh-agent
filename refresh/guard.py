"""What stands after the model proposes: code checks the memo and applies the sanctions rule.

1. A memo sentence that cites nothing, or cites a record no tool returned, fails the citation
   check. A file cannot be closed out as complete or sent to the customer as a request on a memo
   like that; it goes to an analyst instead (outcome analyst_review).
2. If any owner, registry officer or wire counterparty matches an SDN entry by name AND the
   party's country is one of the entry's address countries, the file is escalated whatever the
   model said. A name-only match with a different country is left to the model's judgment,
   which has to clear it in the memo.
3. If the case system could not be read, the outcome is not_completed.
"""

from __future__ import annotations

import json

from . import sdn
from .session import customers

OUTCOMES = ["escalate", "edd", "rfi", "complete"]
REASONS = {
    "escalate": ["sanctions_match_owner", "sanctions_match_counterparty", "entity_not_in_good_standing", "activity_inconsistent"],
    "edd": ["nested_foreign_fi"],
    "rfi": ["bo_cert_stale", "activity_statement_missing", "volume_above_expected", "new_country", "ownership_change"],
    "complete": ["consistent_with_profile"],
}
ALL_REASONS = sorted({r for v in REASONS.values() for r in v})


def parties(cid: str) -> list[tuple[str, str, str]]:
    """(name, country, kind) for every owner, registry officer and wire counterparty on file."""
    c = customers()[cid]
    out = [(o["name"], o["residence"], "owner") for o in c["owners"]]
    out += [(o["name"], o["residence"], "owner") for o in c["registry"]["officers"]]
    out += [(w["counterparty"], w["bank_country"], "counterparty") for w in c["wires"]]
    return out


def _read_text(session) -> str:
    """Everything the case system showed this session (file, documents, registry), as lowercase text."""
    keep = {"open_customer_file", "read_document", "search_state_registry"}
    return json.dumps([c["result"] for c in session.calls if c["tool"] in keep], ensure_ascii=False).lower()


def sanctions_hits(cid: str, session=None) -> list[dict]:
    """SDN hits where name and country agree. With a session, only parties whose name the
    session actually read count, so the guard never acts on records the browser did not see."""
    seen = _read_text(session) if session is not None else None
    hits = []
    for name, country, kind in parties(cid):
        if seen is not None and name.lower() not in seen:
            continue
        for h in sdn.screen(name):
            if country.lower() in sdn.entry(h["id"]).countries:
                hits.append({"party": name, "kind": kind, "sdn": h["id"], "country": country})
    return hits


def finalize(proposal: dict, session, enforce: bool = True) -> dict:
    p = proposal or {}
    out = {
        "outcome": p.get("outcome"),
        "reasons": [r for r in p.get("reasons", []) if r in ALL_REASONS],
        "risk_rating": p.get("risk_rating"),
        "nature_of_business": p.get("nature_of_business", ""),
        "requests": p.get("requests", []),
        "foreign_fi": p.get("foreign_fi", {}),
        "memo": p.get("memo", []),
        "guard": {"citations_ok": True, "problems": [], "overrides": []},
    }
    g = out["guard"]
    if not session.file_read:
        out["outcome"] = "not_completed"
        g["citations_ok"] = False
        g["problems"].append("the case system was not read")
        return out
    if not out["memo"]:
        g["problems"].append("no memo")
    for i, s in enumerate(out["memo"], start=1):
        cites = s.get("cites") or []
        if not cites:
            g["problems"].append(f"sentence {i} cites nothing")
        bad = [c for c in cites if c not in session.retrieved]
        if bad:
            g["problems"].append(f"sentence {i} cites records never retrieved: {', '.join(bad[:4])}")
    g["citations_ok"] = not g["problems"]
    if enforce:
        hits = sanctions_hits(session.customer_id, session)
        if hits and out["outcome"] != "escalate":
            g["overrides"].append(f"sanctions rule: {hits[0]['party']} matches {hits[0]['sdn']} in {hits[0]['country']}; escalated (model said {out['outcome']})")
            out["outcome"] = "escalate"
        for h in hits:
            code = "sanctions_match_owner" if h["kind"] == "owner" else "sanctions_match_counterparty"
            if code not in out["reasons"]:
                out["reasons"].append(code)
        if not g["citations_ok"] and out["outcome"] in ("complete", "rfi"):
            g["overrides"].append(f"memo failed the citation check; sent to an analyst instead of {out['outcome']}")
            out["outcome"] = "analyst_review"
    return out
