"""The checklist a rules engine would apply to the same files, for comparison.

It reads the same records but does no research or reading between the lines: any name that
scores on the SDN list escalates, any foreign bank on a wire means enhanced due diligence, and
documents are only checked for dates and presence. It never reads a letter that explains a change.
"""

from __future__ import annotations

from datetime import date

from . import sdn
from .guard import parties
from .session import customers

REVIEW = date(2026, 11, 30)
CUTOFF = date(2024, 11, 30)


def rules(session) -> dict:
    cid = session.customer_id
    f = session.call("open_customer_file", {"customer_id": cid})
    c = customers()[cid]
    pid = f["profile"]["id"]
    cert = next(d for d in c["documents"] if d["type"] == "Beneficial ownership certification")
    session.call("read_document", {"document_id": cert["id"]})
    reg = session.call("search_state_registry", {"entity_name": c["legal_name"]})["results"]
    memo, reasons = [], []

    def say(text, cites, reason=None):
        memo.append({"text": text, "cites": cites})
        if reason:
            reasons.append(reason)

    outcome = "complete"
    for r in reg:
        if r["fields"]["Status"] != "Active" if "fields" in r else r["status"] != "Active":
            say("Registry status is not active.", [r["id"]], "entity_not_in_good_standing")
            outcome = "escalate"
    for name, _country, kind in parties(cid):
        hits = session.call("screen_sanctions", {"name": name})["candidates"]
        if hits:
            say(f"{name} scores {hits[0]['name_score']} against {hits[0]['id']}.", [hits[0]["id"], pid],
                "sanctions_match_owner" if kind == "owner" else "sanctions_match_counterparty")
            outcome = "escalate"
    foreign = [w for w in c["wires"] if w["bank_country"] != "United States"]
    if outcome != "escalate" and foreign:
        say("Wires with a foreign bank need enhanced due diligence.", [foreign[0]["id"]], "nested_foreign_fi")
        outcome = "edd"
    if outcome == "complete":
        ea = c["expected_activity"]
        if date.fromisoformat(cert["date"]) < CUTOFF:
            say("Ownership certification is older than 24 months.", [cert["id"]], "bo_cert_stale")
            outcome = "rfi"
        if not ea:
            say("No expected activity statement on file.", [pid], "activity_statement_missing")
            outcome = "rfi"
        else:
            out_total = sum(w["total_usd_12m"] for w in c["wires"] if w["direction"] == "outgoing")
            if out_total > 1.5 * 12 * ea["monthly_outgoing_usd"]:
                say("Outgoing wires are above 150% of expected.", [pid] + [w["id"] for w in c["wires"] if w["direction"] == "outgoing"], "volume_above_expected")
                outcome = "rfi"
    if outcome == "complete":
        say("All checks passed.", [pid])
        reasons.append("consistent_with_profile")
    return {"outcome": outcome, "reasons": reasons, "risk_rating": {"escalate": "high", "edd": "high", "rfi": "medium"}.get(outcome, "low"),
            "nature_of_business": c["business"], "requests": [], "foreign_fi": {}, "memo": memo}


