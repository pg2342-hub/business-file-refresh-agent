"""Playwright connector for the case system: the hands of the agent.

Each step names its target by role and visible name, the way a person reads the screen, and
starts from the names the connector was written against. When a vendor update renames or moves
a control, the step fails, and the connector asks a repairer to find the control in the page's
accessibility tree. A repair that works is saved, so the next file uses it without asking again.
Every attempt is logged, which is what the deployment board on the demo page shows.

With repair=None the connector is a fixed-selector bot, the usual first version of an
integration, and it stops at the first control it cannot find.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from playwright.sync_api import Page, sync_playwright

CHROMIUM = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"  # local container; CI uses playwright's own

# What each step is for, and the controls it was written against.
TARGETS = {
    "login_button": ("the button that submits the sign-in form", [("button", "Sign in")]),
    "search_box": ("the text box for searching customers by name or id", [("textbox", "Search customers")]),
    "search_button": ("the button that runs the customer search", [("button", "Search")]),
    "open_file": ("the link that opens customer {cid}'s file from the search results", [("link", "Open file {cid}")]),
    "tab_profile": ("the tab or link that shows the customer's profile or overview", [("link", "Customer profile")]),
    "tab_docs": ("the tab or link that lists the customer's documents or attachments", [("link", "Documents")]),
    "tab_wires": ("the tab or link that shows the customer's wire or payment activity", [("link", "Wire activity")]),
    "reveal_docs": ("the control that reveals the list of documents or attachments", [("button", "Show documents")]),
    "dismiss_blocker": ("the control that gets past this interruption page and back to the customer file", [("button", "Continue")]),
    "next_page": ("the link or button that shows the next page of wire activity", [("link", "Next")]),
}


class NotFound(Exception):
    pass


@dataclass
class Event:
    step: str
    how: str  # "written" (original name worked), "saved" (a saved repair worked), "repaired" (new repair), "failed"
    role: str = ""
    name: str = ""
    cost_usd: float = 0.0


@dataclass
class Portal:
    base: str
    repair: object | None = None  # needs .find(snapshot: str, goal: str) -> (list[(role, name)], cost_usd)
    headless: bool = True
    user: str = "analyst"
    password: str = "shadow-demo"
    saved: dict = field(default_factory=dict)  # step -> list of (role, name) that worked last time
    events: list = field(default_factory=list)

    def __post_init__(self):
        import os

        self._pw = sync_playwright().start()
        exe = CHROMIUM if os.path.exists(CHROMIUM) else None
        self._browser = self._pw.chromium.launch(headless=self.headless, executable_path=exe)
        self.page: Page = self._browser.new_page()
        self.page.set_default_timeout(4000)
        self._logged_in = False

    def close(self):
        self._browser.close()
        self._pw.stop()

    # ---------------- finding and clicking ----------------
    def _try(self, chain: list[tuple[str, str]]) -> bool:
        for role, name in chain:
            loc = self.page.get_by_role(role, name=name, exact=True)
            if loc.count() == 0:
                return False
            loc.first.click(timeout=2500)
            self.page.wait_for_load_state()
        return True

    def _fill_target(self, role: str, name: str, text: str) -> bool:
        loc = self.page.get_by_role(role, name=name, exact=True)
        if loc.count() == 0:
            return False
        loc.first.fill(text)
        return True

    def act(self, step: str, fill: str | None = None, check=None, **fmt) -> None:
        """Do one step. check() says whether the step reached its goal; a click that lands
        somewhere else counts as a miss, so a wrong saved repair is not trusted twice."""
        goal, written = TARGETS[step]
        goal = goal.format(**fmt)
        written = [(r, n.format(**fmt)) for r, n in written]
        tries = [("written", written)]
        if step in self.saved:
            tries.insert(0, ("saved", [(r, n.format(**fmt)) for r, n in self.saved[step]]))

        def run(chain) -> bool:
            ok = self._fill_target(*chain[-1], fill) if fill is not None and len(chain) == 1 else self._try(chain)
            return ok and (check is None or check())

        for how, chain in tries:
            if run(chain):
                self.events.append(Event(step, how, *chain[-1]))
                return
        if self.repair is None:
            self.events.append(Event(step, "failed"))
            raise NotFound(f"{step}: no control named {written[-1][1]!r}")
        snap = self.page.locator("body").aria_snapshot()
        chain, cost = self.repair.find(snap, goal)
        if not chain or not run(chain):
            self.events.append(Event(step, "failed", cost_usd=cost))
            raise NotFound(f"{step}: repair proposed {chain} and it did not reach the goal")
        cid = fmt.get("cid")
        self.saved[step] = [(r, n.replace(cid, "{cid}") if cid else n) for r, n in chain]
        self.events.append(Event(step, "repaired", *chain[-1], cost_usd=cost))

    def _has(self, pattern: str) -> bool:
        return bool(re.search(pattern, self.page.locator("body").inner_text()))

    def _blocked(self) -> bool:
        h = self.page.locator("h1").first
        return h.count() > 0 and bool(re.search(r"session|timed out|expired", h.inner_text(), re.I))

    def _clear_blockers(self) -> None:
        for _ in range(2):
            if not self._blocked():
                return
            self.act("dismiss_blocker", check=lambda: not self._blocked())

    # ---------------- skills ----------------
    def login(self) -> None:
        self.page.goto(self.base + "/login")
        self.page.get_by_label("Username").fill(self.user)
        self.page.get_by_label("Password").fill(self.password)
        self.act("login_button")
        self.page.wait_for_load_state()
        self._logged_in = True

    def open_file(self, cid: str) -> None:
        if not self._logged_in:
            self.login()
        self.page.goto(self.base + "/cases")
        self.act("search_box", fill=cid)
        self.act("search_button")
        self.act("open_file", cid=cid, check=lambda: self._has(re.escape(cid)) or self._blocked())
        self.page.wait_for_load_state()
        self._clear_blockers()

    def _pairs(self) -> dict:
        """Label/value pairs from a definition list or a two-column table, whichever the layout uses."""
        return self.page.evaluate("""() => {
          const out = {};
          document.querySelectorAll('main dt').forEach(dt => { const dd = dt.nextElementSibling; if (dd) out[dt.innerText.trim()] = dd.innerText.trim(); });
          document.querySelectorAll('main table tr').forEach(tr => { const th = tr.querySelector('th'); const td = tr.querySelector('td');
            if (th && td && tr.children.length === 2) out[th.innerText.trim()] = td.innerText.trim(); });
          return out; }""")

    def read_profile(self, cid: str) -> dict:
        self.act("tab_profile", check=lambda: self._blocked() or self._has(r"PRF-\d+"))
        self._clear_blockers()
        fields = self._pairs()
        pid = next((v for v in fields.values() if re.fullmatch(r"PRF-\d+", v)), None)
        if not pid:
            raise NotFound("profile record id not on the page")
        return {"id": pid, "fields": fields}

    def _doc_links(self) -> list[tuple[str, str]]:
        out = []
        for a in self.page.get_by_role("link").all():
            t = a.inner_text().strip()
            m = re.match(r"(DOC-\d+-\d+)\s+(.*)", t)
            if m:
                out.append((m.group(1), m.group(2)))
        return out

    def list_documents(self) -> list[dict]:
        self.act("tab_docs")
        self._clear_blockers()
        links = self._doc_links()
        if not links:
            self.act("reveal_docs", check=lambda: bool(self._doc_links()))
            links = self._doc_links()
        return [{"id": i, "type": t} for i, t in links]

    def read_document(self, doc_id: str) -> dict:
        self.act("tab_docs")
        self._clear_blockers()
        if not self._doc_links():
            self.act("reveal_docs", check=lambda: bool(self._doc_links()))
        link = self.page.get_by_role("link", name=re.compile("^" + re.escape(doc_id) + r"\b"))
        if link.count() == 0:
            raise NotFound(f"{doc_id} not listed")
        link.first.click()
        self.page.wait_for_load_state()
        meta = self.page.locator("main p").first.inner_text()
        return {"id": doc_id, "type": self.page.locator("main h2").first.inner_text(), "meta": meta,
                "text": self.page.locator(".doc").first.inner_text()}

    def _table(self) -> list[dict]:
        return self.page.evaluate("""() => {
          const t = document.querySelector('main table'); if (!t) return [];
          const rows = [...t.querySelectorAll('tr')]; const hdr = [...rows[0].querySelectorAll('th')].map(x => x.innerText.trim());
          return rows.slice(1).map(r => { const o = {}; [...r.querySelectorAll('td')].forEach((td, i) => o[hdr[i]] = td.innerText.trim()); return o; }); }""")

    def read_wires(self) -> list[dict]:
        self.act("tab_wires", check=lambda: self._blocked() or self._has(r"WIR-\d+"))
        self._clear_blockers()
        rows = self._table()
        for _ in range(20):
            m = re.search(r"Page (\d+) of (\d+)", self.page.locator("main").inner_text())
            if not m or m.group(1) == m.group(2):
                break
            here = m.group(0)
            self.act("next_page", check=lambda: not self._has(re.escape(here)))
            self.page.wait_for_load_state()
            rows += self._table()
        out = []
        for r in rows:
            vals = list(r.values())
            rid = next((v for v in vals if re.fullmatch(r"WIR-\d+-\d+", v)), None)
            out.append({"id": rid, "row": r})
        return out

    def read_file(self, cid: str) -> dict:
        """Everything the judgment step needs from the case system, or NotFound."""
        t0 = time.time()
        self.open_file(cid)
        prof = self.read_profile(cid)
        docs = self.list_documents()
        wires = self.read_wires()
        return {"customer": cid, "profile": prof, "documents": docs, "wires": wires, "seconds": round(time.time() - t0, 2)}

    def registry_search(self, name: str) -> list[dict]:
        self.page.goto(self.base + "/registry")
        self.page.get_by_label("Entity name").fill(name)
        self.page.get_by_role("button", name="Search entities").click()
        self.page.wait_for_load_state()
        hits = []
        for a in self.page.get_by_role("link").all():
            t = a.inner_text().strip()
            if re.fullmatch(r"REG-[A-Z]{2}-\d+", t):
                hits.append(t)
        out = []
        for rid in hits[:3]:
            self.page.goto(self.base + "/registry")
            self.page.get_by_label("Entity name").fill(name)
            self.page.get_by_role("button", name="Search entities").click()
            self.page.get_by_role("link", name=rid, exact=True).click()
            self.page.wait_for_load_state()
            fields = self._pairs()
            lists = self.page.evaluate("() => [...document.querySelectorAll('main ul')].map(u => [...u.querySelectorAll('li')].map(l => l.innerText.trim()))")
            out.append({"id": rid, "name": self.page.locator("h1").first.inner_text(), "fields": fields,
                        "officers": lists[0] if lists else [], "filings": lists[1] if len(lists) > 1 else []})
        return out
