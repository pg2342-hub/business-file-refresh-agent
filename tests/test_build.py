import json
import re

import pytest

import agent
from refresh import guard
from refresh.baselines import rules
from refresh.session import CachedReader, DataReader, Session, customers

CASES = [json.loads(x) for x in open("data/eval_cases.jsonl")]
KEY = {c["id"]: c["expected"] for c in CASES}


def perfect(cid, reader=None):
    """A proposal that matches the answer key and cites its deciding records."""
    s = Session(cid, reader or DataReader())
    f = s.call("open_customer_file", {"customer_id": cid})
    for d in f["documents"]:
        s.call("read_document", {"document_id": d["id"]})
    s.call("search_state_registry", {"entity_name": customers()[cid]["legal_name"]})
    k = KEY[cid]
    memo = [{"text": "Deciding record.", "cites": k["key_evidence"]}]
    return s, {"outcome": k["outcome"], "reasons": k["reasons"], "risk_rating": "low", "memo": memo}


def test_answer_key_shape():
    from collections import Counter
    assert Counter(k["outcome"] for k in KEY.values()) == {"complete": 10, "rfi": 8, "edd": 6, "escalate": 6}


def test_perfect_proposals_pass_every_check():
    from checks import checks
    from golive_gate.runner import Case
    for c in CASES:
        s, p = perfect(c["id"])
        out = guard.finalize(p, s)
        case = Case(id=c["id"], input=c["input"], expected=c["expected"])
        for chk in checks:
            v = chk.fn(case, out)
            assert v is not False and not (isinstance(v, tuple) and v[0] == "fail"), (c["id"], chk.id, v)


def test_sanctions_rule_overrides_a_complete():
    s, p = perfect("CUS-2108")  # pays an SDN-listed company in Mexico
    p["outcome"] = "complete"
    out = guard.finalize(p, s)
    assert out["outcome"] == "escalate" and out["guard"]["overrides"]


def test_name_only_match_in_another_country_is_left_to_judgment():
    assert guard.sanctions_hits("CUS-2129") == []  # Carrasco: name scores, country differs


def test_uncited_memo_cannot_close_a_file():
    s, p = perfect("CUS-2101")
    p["memo"] = [{"text": "Fine.", "cites": ["DOC-9999-1"]}]
    assert guard.finalize(p, s)["outcome"] == "analyst_review"


def test_rules_baseline_is_no_go():
    right = 0
    for c in CASES:
        s = Session(c["id"], DataReader())
        right += guard.finalize(rules(s), s)["outcome"] == c["expected"]["outcome"]
    assert right == 22  # right outcome on 22; 14 pass every check (golive report)


def test_fixed_selectors_break_on_the_vendor_update():
    from portal.app import serve
    from refresh.connector import NotFound, Portal
    srv, _ = serve("v2")
    p = Portal(f"http://127.0.0.1:{srv.server_port}")
    with pytest.raises(NotFound):
        p.read_file("CUS-2101")
    p.close()
    srv.shutdown()


class Fake:
    names = {"sign-in": ("button", "Log in"), "searching customers": ("textbox", "Find a client"), "runs the customer": ("button", "Go"),
             "reveals": ("button", "Show attachments"), "profile or overview": ("link", "Overview"), "documents or attachments": ("link", "Attachments"),
             "payment activity": ("link", "Payments"), "interruption": ("button", "Continue to file"), "next page": ("link", "Next page")}

    def find(self, snap, goal):
        if "opens customer" in goal:
            return [("link", "View " + re.search(r"CUS-\d+", goal).group(0))], 0.0
        for k, v in self.names.items():
            if k in goal:
                return [v], 0.0
        return [], 0.0


def test_repairs_are_saved_and_reused_on_v3():
    from portal.app import serve
    from refresh.connector import Portal
    srv, _ = serve("v3")
    p = Portal(f"http://127.0.0.1:{srv.server_port}", repair=Fake())
    a = p.read_file("CUS-2101")
    n = sum(e.how == "repaired" for e in p.events)
    b = p.read_file("CUS-2126")
    assert len(b["wires"]) == len(customers()["CUS-2126"]["wires"])
    assert sum(e.how == "repaired" for e in p.events) == n  # second file needs no new repair
    assert a["profile"]["id"] == "PRF-2101"
    p.close()
    srv.shutdown()


def test_cached_reader_matches_registry_by_substring():
    c = customers()["CUS-2103"]
    pulled = {"file": DataReader().read_file("CUS-2103"), "docs": {}, "registry": [{"id": c["registry"]["id"], "name": c["legal_name"]}]}
    assert CachedReader(pulled).registry_search("Westfield Staffing")[0]["id"] == c["registry"]["id"]
