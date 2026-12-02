"""A stand-in for a bank's legacy case-management system, plus a state business registry.

    python -m portal.app --layout v1 --port 8701

Three layouts of the same system, the way a vendor update changes a screen under a live agent:

  v1  the layout the connector was written against
  v2  a vendor update: tabs, buttons and the search box are renamed, the profile becomes a table
  v3  v2 plus a session timeout page before each file, attachments folded behind a button,
      and wire activity split across pages

The registry site does not change. Standard library only, so it runs anywhere CI does.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
CUSTOMERS = {c["id"]: c for c in json.loads((ROOT / "data" / "bank" / "customers.json").read_text(encoding="utf-8"))}
USER, PASSWORD = "analyst", "shadow-demo"  # demo login for the invented system, not a real credential

LABELS = {
    "v1": {"title": "CaseDesk", "search_label": "Search customers", "search_btn": "Search", "open": "Open file",
           "tabs": ("Customer profile", "Documents", "Wire activity", "Refresh memo"), "login_btn": "Sign in",
           "save": "Save draft memo"},
    "v2": {"title": "CaseDesk 7", "search_label": "Find a client", "search_btn": "Go", "open": "View",
           "tabs": ("Overview", "Attachments", "Payments", "Review notes"), "login_btn": "Log in",
           "save": "Submit for review"},
}
LABELS["v3"] = dict(LABELS["v2"])

E = html.escape


def page(title: str, body: str) -> bytes:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{E(title)}</title>
<style>body{{font-family:Arial,sans-serif;margin:0;background:#eef1f4;color:#222}} header{{background:#2b4a6f;color:#fff;padding:8px 16px}}
main{{padding:16px;max-width:1100px}} table{{border-collapse:collapse;background:#fff}} td,th{{border:1px solid #c5cbd3;padding:4px 8px;font-size:13px;text-align:left}}
nav a{{margin-right:14px}} .doc{{background:#fff;border:1px solid #c5cbd3;padding:12px;white-space:pre-wrap}}</style></head>
<body><header>{E(title)}</header><main>{body}</main></body></html>""".encode()


class State:
    def __init__(self, layout: str):
        self.layout = layout
        self.sessions: set[str] = set()
        self.seen_timeout: set[tuple[str, str]] = set()
        self.memos: list[dict] = []
        self.lock = threading.Lock()


def make_handler(state: State):
    L = LABELS[state.layout]
    v3 = state.layout == "v3"

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _sid(self):
            c = SimpleCookie(self.headers.get("Cookie", ""))
            return c["sid"].value if "sid" in c else None

        def _send(self, body: bytes, status=200, headers=None):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _redirect(self, to, headers=None):
            self.send_response(303)
            self.send_header("Location", to)
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()

        def _form(self):
            n = int(self.headers.get("Content-Length") or 0)
            return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}

        # ---------------- GET ----------------
        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            p = u.path
            if p.startswith("/registry"):
                return self._registry(p, q)
            if p == "/login":
                return self._send(page(L["title"], f"""<h1>Sign in to {E(L['title'])}</h1><form method="post" action="/login">
<p><label for="u">Username</label> <input id="u" name="u"></p><p><label for="p">Password</label> <input id="p" name="p" type="password"></p>
<p><button type="submit">{E(L['login_btn'])}</button></p></form>"""))
            sid = self._sid()
            if sid not in state.sessions:
                return self._redirect("/login")
            if p in ("/", "/cases"):
                return self._cases(q.get("q", ""))
            m = re.fullmatch(r"/file/(CUS-\d+)(?:/(\w+))?(?:/(DOC-\d+-\d+))?", p)
            if m and m.group(1) in CUSTOMERS:
                c = CUSTOMERS[m.group(1)]
                if v3 and (sid, c["id"]) not in state.seen_timeout and q.get("resume") != "1":
                    state.seen_timeout.add((sid, c["id"]))
                    return self._send(page(L["title"], f"""<h1>Your session has timed out</h1><p>For security, open files are closed after inactivity.</p>
<form method="get" action="/file/{c['id']}"><input type="hidden" name="resume" value="1"><button type="submit">Continue to file</button></form>"""))
                return self._file(c, m.group(2) or "profile", m.group(3), q)
            return self._send(page(L["title"], "<h1>Not found</h1>"), 404)

        def do_POST(self):
            u = urlparse(self.path)
            f = self._form()
            if u.path == "/login":
                if f.get("u") == USER and f.get("p") == PASSWORD:
                    sid = f"s{len(state.sessions) + 1}{id(self)}"
                    state.sessions.add(sid)
                    return self._redirect("/cases", {"Set-Cookie": f"sid={sid}; Path=/"})
                return self._send(page(L["title"], "<h1>Sign in failed</h1><p><a href='/login'>Try again</a></p>"), 401)
            m = re.fullmatch(r"/file/(CUS-\d+)/memo", u.path)
            if m and self._sid() in state.sessions:
                with state.lock:
                    state.memos.append({"customer": m.group(1), "memo": f.get("memo", "")})
                return self._send(page(L["title"], f"<h1>Saved to the review queue</h1><p>Shadow mode: {m.group(1)} is unchanged. An analyst reviews this memo.</p>"))
            return self._send(page(L["title"], "<h1>Not found</h1>"), 404)

        # ---------------- pages ----------------
        def _cases(self, query: str):
            rows = [c for c in CUSTOMERS.values() if query.lower() in (c["id"] + " " + c["legal_name"]).lower()] if query else []
            body = f"""<h1>Customers</h1><form method="get" action="/cases" role="search"><label for="q">{E(L['search_label'])}</label>
<input id="q" name="q" value="{E(query)}"> <button type="submit">{E(L['search_btn'])}</button></form>"""
            if query:
                body += "<table><tr><th>Customer</th><th>Name</th><th></th></tr>" + "".join(
                    f"<tr><td>{c['id']}</td><td>{E(c['legal_name'])}</td><td><a href='/file/{c['id']}' aria-label='{E(L['open'])} {c['id']}'>{E(L['open'])}</a></td></tr>"
                    for c in rows) + "</table>"
            self._send(page(L["title"], body))

        def _nav(self, c):
            t = L["tabs"]
            return (f"<nav aria-label='File sections'><a href='/file/{c['id']}/profile'>{E(t[0])}</a><a href='/file/{c['id']}/docs'>{E(t[1])}</a>"
                    f"<a href='/file/{c['id']}/wires'>{E(t[2])}</a><a href='/file/{c['id']}/memo'>{E(t[3])}</a></nav>")

        def _file(self, c, tab, doc_id, q):
            head = f"<h1>{E(c['legal_name'])} ({c['id']})</h1>" + self._nav(c)
            if tab == "profile":
                ea = c["expected_activity"]
                fields = [("Profile record", c["profile_id"]), ("Legal name", c["legal_name"]), ("State of formation", c["state"]),
                          ("Stated business", c["business"]), ("NAICS", c["naics"]), ("Onboarded", c["onboarded"]),
                          ("Last review", c["last_review"]), ("Current risk rating", c["risk_rating"]), ("Account purpose", c["account_purpose"]),
                          ("Beneficial owners", "; ".join(f"{o['name']} ({o['percent']}%, {o['residence']})" for o in c["owners"])),
                          ("Owner identification note", c["owner_note"] or "none"),
                          ("Expected activity", "No expected activity statement on file" if not ea else
                           f"{ea['monthly_outgoing_wires']} outgoing wires a month, ${ea['monthly_outgoing_usd']:,} a month; "
                           f"{ea['monthly_incoming_wires']} incoming wires a month, ${ea['monthly_incoming_usd']:,} a month; countries {', '.join(ea['countries'])}")]
                if state.layout == "v1":
                    body = "<dl>" + "".join(f"<dt>{E(k)}</dt><dd>{E(v)}</dd>" for k, v in fields) + "</dl>"
                else:
                    ren = {"Legal name": "Registered name", "Stated business": "Business description", "Current risk rating": "Risk tier",
                           "Expected activity": "Anticipated activity", "Beneficial owners": "UBOs"}
                    body = "<table><caption>Client overview</caption>" + "".join(
                        f"<tr><th scope='row'>{E(ren.get(k, k))}</th><td>{E(v)}</td></tr>" for k, v in fields) + "</table>"
                return self._send(page(L["title"], head + body))
            if tab == "docs":
                if doc_id:
                    d = next((d for d in c["documents"] if d["id"] == doc_id), None)
                    if not d:
                        return self._send(page(L["title"], head + "<p>Document not found</p>"), 404)
                    return self._send(page(L["title"], head + f"<h2>{E(d['type'])}</h2><p>{d['id']} dated {d['date']}</p><div class='doc'>{E(d['text'])}</div>"))
                lst = "<ul>" + "".join(f"<li><a href='/file/{c['id']}/docs/{d['id']}'>{d['id']} {E(d['type'])}</a> ({d['date']})</li>" for d in c["documents"]) + "</ul>"
                if v3 and q.get("show") != "1":
                    lst = f"<p>{len(c['documents'])} attachments.</p><form method='get'><input type='hidden' name='show' value='1'><button type='submit'>Show attachments</button></form>"
                return self._send(page(L["title"], head + lst))
            if tab == "wires":
                rows = c["wires"]
                per = 2 if v3 else 100
                pg = int(q.get("page", "1"))
                pages = max(1, -(-len(rows) // per))
                show = rows[(pg - 1) * per: pg * per]
                hdr = ("Ref", "Direction", "Counterparty", "Counterparty bank", "BIC", "Bank country", "Count (12 mo)", "Total USD (12 mo)", "Reference") \
                    if state.layout == "v1" else ("Reference no.", "In/Out", "Party", "Party bank", "SWIFT", "Country", "Items", "Amount (USD)", "Memo")
                body = "<table><tr>" + "".join(f"<th>{h}</th>" for h in hdr) + "</tr>" + "".join(
                    f"<tr><td>{w['id']}</td><td>{w['direction']}</td><td>{E(w['counterparty'])}</td><td>{E(w['bank'])}</td><td>{w['bic']}</td>"
                    f"<td>{E(w['bank_country'])}</td><td>{w['count_12m']}</td><td>{w['total_usd_12m']:,}</td><td>{E(w['reference'])}</td></tr>" for w in show) + "</table>"
                if pages > 1:
                    body += f"<p>Page {pg} of {pages}</p>"
                    if pg < pages:
                        body += f"<a href='/file/{c['id']}/wires?page={pg + 1}'>Next page</a>"
                return self._send(page(L["title"], head + body))
            if tab == "memo":
                return self._send(page(L["title"], head + f"""<form method="post" action="/file/{c['id']}/memo"><label for="memo">Memo</label><br>
<textarea id="memo" name="memo" rows="12" cols="100"></textarea><br><button type="submit">{E(L['save'])}</button></form>"""))
            self._send(page(L["title"], head + "<p>Unknown section</p>"), 404)

        def _registry(self, p, q):
            title = "State Business Entity Search"
            if p == "/registry":
                name = q.get("name", "")
                body = """<h1>Business entity search</h1><form method="get" action="/registry"><label for="n">Entity name</label>
<input id="n" name="name" value="%s"> <button type="submit">Search entities</button></form>""" % E(name)
                if name:
                    hits = [c for c in CUSTOMERS.values() if name.lower() in c["registry"]["name"].lower()]
                    body += "<table><tr><th>File number</th><th>Entity</th><th>State</th><th>Status</th></tr>" + "".join(
                        f"<tr><td><a href='/registry/{c['registry']['id']}'>{c['registry']['id']}</a></td><td>{E(c['registry']['name'])}</td>"
                        f"<td>{E(c['registry']['state'])}</td><td>{E(c['registry']['status'])}</td></tr>" for c in hits) + "</table>"
                    if not hits:
                        body += "<p>No entities found.</p>"
                return self._send(page(title, body))
            m = re.fullmatch(r"/registry/(REG-[A-Z]{2}-\d+)", p)
            c = next((c for c in CUSTOMERS.values() if m and c["registry"]["id"] == m.group(1)), None)
            if not c:
                return self._send(page(title, "<h1>Not found</h1>"), 404)
            r = c["registry"]
            body = (f"<h1>{E(r['name'])}</h1><dl><dt>File number</dt><dd>{r['id']}</dd><dt>State</dt><dd>{E(r['state'])}</dd>"
                    f"<dt>Status</dt><dd>{E(r['status'])}</dd><dt>Formed</dt><dd>{r['formed']}</dd><dt>Registered agent</dt><dd>{E(r['registered_agent'])}</dd></dl>"
                    "<h2>Officers and managers</h2><ul>" + "".join(f"<li>{E(o['name'])}, {E(o['title'])}, {E(o['residence'])}</li>" for o in r["officers"]) + "</ul>"
                    "<h2>Filing history</h2><ul>" + ("".join(f"<li>{E(x)}</li>" for x in r["filings"]) or "<li>No amendments</li>") + "</ul>")
            self._send(page(title, body))

    return H


def serve(layout: str, port: int = 0) -> tuple[ThreadingHTTPServer, State]:
    state = State(layout)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, state


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", default="v1", choices=["v1", "v2", "v3"])
    ap.add_argument("--port", type=int, default=8701)
    a = ap.parse_args()
    srv, _ = serve(a.layout, a.port)
    print(f"CaseDesk {a.layout} on http://127.0.0.1:{a.port}/login (user {USER})")
    threading.Event().wait()
