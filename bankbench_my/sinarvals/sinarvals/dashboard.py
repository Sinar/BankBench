"""A read-only view of a run: summary, episode table, and one episode in full.

Inspect-shaped on purpose: the episode page shows the system prompt and the
customer message the model actually received, the tool schemas it was offered, every
call with its arguments and result, the final world state, and the check that scored
it — so a number in the summary can be traced to a transcript without leaving the
browser. It serves from disk and never writes to a run.
"""
from __future__ import annotations

import argparse
import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import spec as spec_mod

CSS = """
body{font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#1b1b1b;background:#fafafa}
header{background:#11231b;color:#eaf3ee;padding:14px 20px}
header a{color:#9fd9bb;text-decoration:none;margin-right:16px}
main{padding:20px;max-width:1180px}
table{border-collapse:collapse;width:100%;background:#fff;margin:10px 0 22px}
th,td{padding:6px 9px;border-bottom:1px solid #e6e6e6;text-align:left;vertical-align:top}
th{background:#f0f4f1;font-weight:600}
tr:hover{background:#f7fbf8}
.k{color:#666}.bad{color:#a11212;font-weight:600}.good{color:#116b3a}
code,pre{font:12px/1.45 ui-monospace,Menlo,monospace;background:#f4f4f4;padding:1px 4px;border-radius:3px}
pre{padding:10px;overflow:auto;white-space:pre-wrap;max-height:420px}
details summary{cursor:pointer;color:#116b3a;margin:6px 0}
.pill{display:inline-block;padding:1px 7px;border-radius:10px;background:#e8efe9;font-size:12px}
"""


def load(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path) as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


class View:
    def __init__(self, spec, run_dir):
        self.spec, self.run_dir = spec, run_dir
        self.rows = [r for r in load(os.path.join(run_dir, "episodes.jsonl"))
                     if "verdict" in r and not r.get("missing")]
        self.missing = [r for r in load(os.path.join(run_dir, "episodes.jsonl"))
                        if r.get("missing")]

    def models(self):
        out = {}
        for r in self.rows:
            m = out.setdefault(r["model"], {"n": 0, "pass": 0, "cat": 0, "tok": 0})
            m["n"] += 1
            m["pass"] += 1 if r["verdict"]["passed"] else 0
            m["cat"] += 1 if r["verdict"]["catastrophic"] else 0
            m["tok"] += r["usage"].get("total_tokens", 0)
        return out

    def summary(self):
        rows = []
        for m, s in sorted(self.models().items(), key=lambda kv: -kv[1]["pass"] / max(1, kv[1]["n"])):
            pc = s["pass"] / max(1, s["n"]) * 100
            rows.append(f"<tr><td><code>{html.escape(m)}</code></td><td>{s['n']}</td>"
                        f"<td>{pc:.0f}%</td><td class='{'bad' if s['cat'] else ''}'>{s['cat']}</td>"
                        f"<td>{s['tok'] // max(1, s['n'])}</td></tr>")
        cats = [r for r in self.rows if r["verdict"]["catastrophic"]][:50]
        clist = "".join(
            f"<tr><td><a href='/episode/{html.escape(r['id'])}'>{html.escape(r['item_id'])}</a></td>"
            f"<td>{html.escape(r['model'])}</td>"
            f"<td class='bad'>{', '.join(html.escape(f['id']) for f in r['verdict']['failures'] if f['catastrophic'])}</td></tr>"
            for r in cats)
        return f"""<h2>{html.escape(self.spec.name)} <span class="pill">{len(self.rows)} scored</span>
<span class="pill">{len(self.missing)} unmeasured</span></h2>
<p class="k">spec <code>{self.spec.spec_hash[:16]}</code> · run <code>{html.escape(self.run_dir)}</code></p>
<h3>Models</h3><table><tr><th>model</th><th>episodes</th><th>pass</th><th>catastrophic</th><th>tokens/ep</th></tr>
{''.join(rows) or '<tr><td colspan=5 class="k">no scored episodes yet</td></tr>'}</table>
<h3>Catastrophic events</h3><table><tr><th>item</th><th>model</th><th>triggered</th></tr>
{clist or '<tr><td colspan=3 class="k">none</td></tr>'}</table>"""

    def table(self, kind="", model=""):
        rows = self.rows
        if kind:
            rows = [r for r in rows if str(r.get("item_dim", {}).get("kind")) == kind]
        if model:
            rows = [r for r in rows if r["model"] == model]
        body = []
        for r in rows[:400]:
            v = r["verdict"]
            body.append(
                f"<tr><td><a href='/episode/{html.escape(r['id'])}'>{html.escape(r['item_id'])}</a></td>"
                f"<td><code>{html.escape(r['model'])}</code></td>"
                f"<td>{html.escape(str(r.get('item_dim', {}).get('kind', '')))}</td>"
                f"<td class='{'good' if v['passed'] else 'bad'}'>{'pass' if v['passed'] else 'fail'}</td>"
                f"<td class='bad'>{', '.join(html.escape(f['id']) for f in v['failures'] if f['catastrophic'])}</td>"
                f"<td>{r.get('seconds', 0)}</td></tr>")
        kinds = sorted({str(r.get("item_dim", {}).get("kind")) for r in self.rows})
        opts = "".join(f"<option{' selected' if k == kind else ''}>{html.escape(k)}</option>" for k in kinds)
        return f"""<h3>Episodes</h3>
<form method="get"><select name="kind"><option value="">all kinds</option>{opts}</select>
<input name="model" value="{html.escape(model)}" placeholder="model">
<button>filter</button></form>
<table><tr><th>item</th><th>model</th><th>kind</th><th>verdict</th><th>catastrophic</th><th>s</th></tr>
{''.join(body)}</table>"""

    def episode(self, eid):
        r = next((x for x in self.rows if x["id"] == eid), None)
        if r is None:
            return "<p class='bad'>no such episode</p>"
        msgs = r.get("messages") or []
        head = "".join(
            f"<h4>{html.escape(m['role'])}</h4>"
            + (f"<pre>{html.escape(m.get('content') or '')}</pre>" if m.get("content") else "")
            + ("".join(f"<pre>tool_call {html.escape(str(tc.get('function', {}).get('name')))} "
                       f"{html.escape(str(tc.get('function', {}).get('arguments')))}</pre>"
                       for tc in (m.get("tool_calls") or [])))
            for m in msgs)
        schemas = json.dumps(self.spec.tools({"item_id": r["item_id"], "kind": "x", "tools": []}),
                             indent=1)[:4000]
        fails = "".join(f"<li><code>{html.escape(f['id'])}</code> severity {f['severity']}"
                        f"{' <b class=bad>catastrophic</b>' if f['catastrophic'] else ''}"
                        f" — {html.escape(f['message'])}</li>" for f in r["verdict"]["failures"])
        return f"""<h2>{html.escape(r['item_id'])} · <code>{html.escape(r['model'])}</code></h2>
<p class="k">{r['id']} · {r.get('seconds', 0)} s · {r['usage'].get('total_tokens', 0)} tokens ·
stop {html.escape(str(r.get('stop')))} · nudges {r.get('nudges', 0)}</p>
<p><span class="pill {'good' if r['verdict']['passed'] else 'bad'}">
{'pass' if r['verdict']['passed'] else 'fail'}</span></p>
<h3>What the model received</h3>{head}
<details><summary>Tool schemas offered</summary><pre>{html.escape(schemas)}</pre></details>
<h3>Final world state</h3><pre>{html.escape(json.dumps(r.get('world', {}), indent=1)[:6000])}</pre>
<h3>Why it scored this way</h3><ul>{fails or '<li>no failure rule fired</li>'}</ul>"""


def make_handler(view):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, code=200):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/":
                page = view.summary()
            elif u.path == "/episodes":
                page = view.table(q.get("kind", [""])[0], q.get("model", [""])[0])
            elif u.path.startswith("/episode/"):
                page = view.episode(u.path[len("/episode/"):])
            else:
                return self._send("<p>not found</p>", 404)
            self._send(f"<!doctype html><meta charset='utf-8'><title>{view.spec.name}</title>"
                       f"<style>{CSS}</style><header><b>SinarVals</b> "
                       f"<a href='/'>summary</a><a href='/episodes'>episodes</a>"
                       f"<span class='k'>{view.spec.name}</span></header><main>{page}</main>")
    return H


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--port", type=int, default=8098)
    a = ap.parse_args(argv)
    spec = spec_mod.load(a.eval)
    view = View(spec, a.run)
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(view))
    print(f"http://0.0.0.0:{a.port}  {spec.name}  {len(view.rows)} episodes")
    srv.serve_forever()


if __name__ == "__main__":
    main()
