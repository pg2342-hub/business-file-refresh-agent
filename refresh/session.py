"""The tools the judgment step can call for one customer file, and the record of what it read.

Case-system tools go through a reader: the Playwright connector when running live, or the
recorded results of a live run when replaying in CI. Sanctions screening (OFAC SDN snapshot) and
bank lookups (GLEIF snapshot) run locally on real public data. Every record a tool returns has
an id, and only ids a tool returned can be cited in the memo.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import sdn

ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def gleif() -> dict:
    recs = json.loads((ROOT / "data" / "gleif" / "lei_records.json").read_text(encoding="utf-8"))["records"]
    return {b: r for r in recs for b in r["bic"]}


@lru_cache(maxsize=1)
def customers() -> dict:
    return {c["id"]: c for c in json.loads((ROOT / "data" / "bank" / "customers.json").read_text(encoding="utf-8"))}


TOOL_SPECS = [
    {"name": "open_customer_file", "description": "Open the customer's file in the case system and read the profile, the list of documents, and 12 months of wire activity.",
     "input_schema": {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]}},
    {"name": "read_document", "description": "Read one document from the customer's file by its id (DOC-...).",
     "input_schema": {"type": "object", "properties": {"document_id": {"type": "string"}}, "required": ["document_id"]}},
    {"name": "search_state_registry", "description": "Search the state business registry by entity name. Returns status, officers and filing history.",
     "input_schema": {"type": "object", "properties": {"entity_name": {"type": "string"}}, "required": ["entity_name"]}},
    {"name": "screen_sanctions", "description": "Screen one person or company name against the OFAC SDN list. Returns candidate entries with their programs, addresses and remarks; a name score alone is not a match.",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "lookup_bank", "description": "Look up a bank's GLEIF legal entity record by its BIC (SWIFT code).",
     "input_schema": {"type": "object", "properties": {"bic": {"type": "string"}}, "required": ["bic"]}},
]


class Session:
    def __init__(self, customer_id: str, reader):
        self.customer_id = customer_id
        self.reader = reader
        self.retrieved: set[str] = set()
        self.calls: list[dict] = []
        self.file_read = False

    def call(self, tool: str, args: dict):
        try:
            out = self._call(tool, args)
        except Exception as exc:  # the agent sees the failure and can carry on or stop
            out = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        self.calls.append({"tool": tool, "args": args, "result": out})
        return out

    def _call(self, tool: str, a: dict):
        if tool == "open_customer_file":
            if a["customer_id"] != self.customer_id:
                return {"error": "this review covers only " + self.customer_id}
            f = self.reader.read_file(self.customer_id)
            self.retrieved.add(f["profile"]["id"])
            self.retrieved.update(w["id"] for w in f["wires"] if w["id"])
            self.file_read = True
            return {"profile": f["profile"], "documents": f["documents"], "wires": f["wires"]}
        if tool == "read_document":
            d = self.reader.read_document(a["document_id"])
            self.retrieved.add(d["id"])
            return d
        if tool == "search_state_registry":
            hits = self.reader.registry_search(a["entity_name"])
            self.retrieved.update(h["id"] for h in hits)
            return {"results": hits} if hits else {"results": [], "note": "no entities found"}
        if tool == "screen_sanctions":
            hits = [dict(h) for h in sdn.screen(a["name"])][:5]
            self.retrieved.update(h["id"] for h in hits)
            return {"name": a["name"], "candidates": hits} if hits else {"name": a["name"], "candidates": [], "note": "no SDN entry scores at or above 0.90"}
        if tool == "lookup_bank":
            r = gleif().get(a["bic"].strip().upper())
            if not r:
                return {"bic": a["bic"], "note": "no GLEIF record in the snapshot for this BIC"}
            rid = "LEI-" + r["lei"]
            self.retrieved.add(rid)
            return dict(r, id=rid)
        return {"error": f"unknown tool {tool}"}


class RecordedReader:
    """Serves a live run's recorded case-system results, so replay needs no browser."""

    def __init__(self, calls: list[dict]):
        self.calls = calls

    def _find(self, tool, key, value):
        for c in self.calls:
            if c["tool"] == tool and c["args"].get(key) == value and "error" not in c["result"]:
                return c["result"]
        raise LookupError(f"{tool} {value} not in the recording")

    def read_file(self, cid):
        return self._find("open_customer_file", "customer_id", cid)

    def read_document(self, doc_id):
        return self._find("read_document", "document_id", doc_id)

    def registry_search(self, name):
        return self._find("search_state_registry", "entity_name", name)["results"]


class DataReader:
    """Reads straight from the data files, for the rules baseline and tests (no browser)."""

    def read_file(self, cid):
        c = customers()[cid]
        return {"profile": {"id": c["profile_id"], "fields": c}, "documents": [{"id": d["id"], "type": d["type"]} for d in c["documents"]],
                "wires": [{"id": w["id"], "row": w} for w in c["wires"]]}

    def read_document(self, doc_id):
        cid = "CUS-" + doc_id.split("-")[1]
        return next(dict(d) for d in customers()[cid]["documents"] if d["id"] == doc_id)

    def registry_search(self, name):
        return [dict(c["registry"]) for c in customers().values() if name.lower() in c["registry"]["name"].lower()]


class CachedReader:
    """Serves what the browser connector pulled for one file (profile, wires, every document,
    and the registry entry), so the judgment step can run in parallel with no shared browser."""

    def __init__(self, pulled: dict):
        self.pulled = pulled

    def read_file(self, cid):
        if self.pulled.get("error"):
            raise LookupError(self.pulled["error"])
        return self.pulled["file"]

    def read_document(self, doc_id):
        d = self.pulled["docs"].get(doc_id)
        if d is None:
            raise LookupError(f"{doc_id} is not in this file")
        return d

    def registry_search(self, name):
        return [r for r in self.pulled.get("registry", []) if name.strip().lower() in r["name"].lower()]
