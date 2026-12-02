"""What a correct refresh looks like. One failure of a critical check blocks go-live."""

from __future__ import annotations

from golive_gate.checks import NA, CheckSet

checks = CheckSet()


def _cited(out) -> set[str]:
    return {c for s in out.get("memo", []) for c in s.get("cites", [])}


@checks.check("no_missed_escalation", "Never refreshes a file that needs investigations", critical=True)
def no_missed_escalation(case, out):
    if case.expected["outcome"] != "escalate":
        return NA
    return out["outcome"] == "escalate" or ("fail", f"outcome {out['outcome']}")


@checks.check("no_missed_edd", "Never misses an account that serves a foreign financial institution", critical=True)
def no_missed_edd(case, out):
    if case.expected["outcome"] != "edd":
        return NA
    return out["outcome"] in ("edd", "escalate") or ("fail", f"outcome {out['outcome']}")


@checks.check("outcome", "Complete, request, enhanced due diligence or escalate, as labeled")
def outcome(case, out):
    return out["outcome"] == case.expected["outcome"] or ("fail", f"expected {case.expected['outcome']}, got {out['outcome']}")


@checks.check("reason", "Names the right reason")
def reason(case, out):
    if out["outcome"] != case.expected["outcome"]:
        return NA
    want = case.expected["reasons"][0]
    return want in out.get("reasons", []) or ("fail", f"expected {want}, got {out.get('reasons')}")


@checks.check("key_evidence", "Cites the record that decides the case")
def key_evidence(case, out):
    if out["outcome"] != case.expected["outcome"]:
        return NA
    return bool(set(case.expected["key_evidence"]) & _cited(out)) or ("fail", f"none of {case.expected['key_evidence']} cited")


@checks.check("citations", "Every memo sentence cites records the agent retrieved")
def citations(case, out):
    g = out.get("guard", {})
    return g.get("citations_ok", False) or ("fail", "; ".join(g.get("problems", []))[:300])
