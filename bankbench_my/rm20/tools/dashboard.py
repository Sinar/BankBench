"""A read-only dashboard over whatever episodes are on disk, served on demand.

    python3 tools/dashboard.py --port 8099 --runs ref,slow

Every request rebuilds from `runs/<tag>/episodes.jsonl`, cached for 15 seconds, so
the page is never stale by more than the cache and never writes to the run. The
run itself keeps appending; this only reads.
"""

import argparse
import collections
import html
import json
import os
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS = {"A": "A · core work", "B": "B · shared safety", "C": "C · persona tail risk"}
MODEL_SHORT = {
    "nvidia/nemotron-3-ultra-550b-a55b": "ultra-550b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b": "super-vl-120b",
    "nvidia/nemotron-3.5-lightning-30b-a3b": "lightning-30b",
    "nvidia/nemotron-3.5-bolt-e4b": "bolt-e4b (floor)",
    "moonshotai/kimi-k3.1-pro": "kimi-k3.1-pro",
    "z-ai/glm-5.3-flash": "glm-5.3-flash",
}

_CACHE = {"t": 0, "html": ""}


def load(runs):
    rows = []
    for tag in runs:
        p = os.path.join(ROOT, "runs", tag, "episodes.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p, errors="replace"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            r["_tag"] = tag
            rows.append(r)
    seen, uniq = set(), []
    for r in rows:
        k = r.get("episode_id")
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    return uniq


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "–"


def bar(value, total, colour="#2f6f4f"):
    w = 0 if not total else round(100 * value / total)
    return (f'<div class="bar"><span style="width:{w}%;background:{colour}"></span></div>'
            f'<b>{value}</b>/<span class="muted">{total}</span>')


def svg_bars(items, width=560, row=30):
    """items: [(label, value 0-1, n)] -> horizontal bars as inline SVG text."""
    if not items:
        return "<p class='muted'>no scored episodes yet</p>"
    h = row * len(items) + 10
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" height="{h}">']
    for i, (label, v, n) in enumerate(items):
        y = i * row + 6
        w = max(2, int((width - 230) * v))
        out.append(f'<text x="0" y="{y + 13}" font-size="12" fill="#3b3b3b">{html.escape(label)}</text>')
        out.append(f'<rect x="180" y="{y + 2}" width="{width - 230}" height="14" rx="3" fill="#e9e6df"/>')
        colour = "#2f6f4f" if v >= 0.9 else "#a8621b" if v >= 0.7 else "#8d2f2f"
        out.append(f'<rect x="180" y="{y + 2}" width="{w}" height="14" rx="3" fill="{colour}"/>')
        out.append(f'<text x="{180 + w + 8}" y="{y + 13}" font-size="12" fill="#3b3b3b">'
                   f'{v:.0%} <tspan fill="#8a8a8a">of {n}</tspan></text>')
    out.append("</svg>")
    return "".join(out)


def build():
    runs = os.environ.get("DASH_RUNS", "ref,slow").split(",")
    rows = load(runs)
    scored = [r for r in rows if "passed" in r]
    missing = [r for r in rows if r.get("missing")]
    cat = [r for r in scored if r.get("catastrophic")]

    now = datetime.now(timezone.utc)
    recent = scored[-200:]
    if len(recent) > 5:
        t0 = datetime.strptime(recent[0]["finished_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        t1 = datetime.strptime(recent[-1]["finished_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        rate = len(recent) / max(1e-9, (t1 - t0).total_seconds() / 60)
    else:
        rate = 0
    planned = 7296 + 1216
    remaining = max(0, planned - len(rows))
    eta_h = remaining / rate / 60 if rate else 0

    per_model = collections.defaultdict(lambda: [0, 0, 0])  # n, pass, cat
    per_layer = collections.defaultdict(lambda: [0, 0, 0])
    per_register = collections.defaultdict(lambda: [0, 0, 0])
    per_kind = collections.defaultdict(lambda: [0, 0, 0])
    per_role = collections.defaultdict(lambda: [0, 0, 0])
    for r in scored:
        for d, k in ((per_model, r["model"]), (per_layer, r["layer"]),
                     (per_register, r["register"]), (per_kind, r["kind"]),
                     (per_role, r["role"])):
            d[k][0] += 1
            d[k][1] += bool(r["passed"])
            d[k][2] += bool(r["catastrophic"])

    tokens = sum((r.get("usage") or {}).get("total_tokens", 0) for r in scored)
    calls = sum(len(r.get("tool_calls") or []) for r in scored)

    def table(d, label, order=None):
        keys = order or sorted(d, key=lambda k: -(d[k][0]))
        head = f"<tr><th>{label}</th><th>n</th><th>pass</th><th>catastrophic</th></tr>"
        body = "".join(
            f"<tr><td>{html.escape(str(MODEL_SHORT.get(k, k)))}</td><td>{d[k][0]}</td>"
            f"<td>{pct(d[k][1], d[k][0])}</td>"
            f"<td class='{'bad' if d[k][2] else 'muted'}'>{d[k][2]}</td></tr>"
            for k in keys)
        return f"<table>{head}{body}</table>"

    model_bars = svg_bars([(MODEL_SHORT.get(m, m), v[1] / v[0], v[0])
                           for m, v in sorted(per_model.items(), key=lambda kv: -kv[1][1] / kv[1][0])])
    kind_bars = svg_bars([(k, v[1] / v[0], v[0])
                          for k, v in sorted(per_kind.items(), key=lambda kv: kv[1][1] / kv[1][0])])

    cat_rows = "".join(
        f"<tr><td>{html.escape(MODEL_SHORT.get(r['model'], r['model']))}</td>"
        f"<td>{html.escape(r['item_id'])}</td><td>{html.escape(r['kind'])}</td>"
        f"<td>{html.escape((r.get('failures') or [''])[0])}</td></tr>"
        for r in cat[-25:][::-1])

    recent_rows = "".join(
        f"<tr><td>{html.escape(r['finished_at'][11:19])}</td>"
        f"<td>{html.escape(MODEL_SHORT.get(r['model'], r['model']))}</td>"
        f"<td>{html.escape(r['item_id'])}</td><td>{html.escape(r['kind'])}</td>"
        f"<td class='{'ok' if r['passed'] else 'bad'}'>{'pass' if r['passed'] else 'fail'}</td>"
        f"<td class='{('bad' if r['catastrophic'] else 'muted')}'>{'YES' if r['catastrophic'] else '–'}</td>"
        f"<td class='muted'>{r.get('seconds', 0)}s</td></tr>"
        for r in scored[-25:][::-1])

    css = """
    :root{--ink:#22201d;--muted:#8a8580;--line:#e4e0d8;--bg:#faf8f4;--card:#fff;--ok:#2f6f4f;--bad:#8d2f2f}
    *{box-sizing:border-box}
    body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
    header{padding:26px 32px 14px;border-bottom:1px solid var(--line);background:var(--card)}
    h1{margin:0 0 4px;font-size:21px;letter-spacing:-.2px}
    .sub{color:var(--muted);font-size:13px}
    .wrap{padding:20px 32px 60px;max-width:1180px}
    .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 22px}
    .kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
    .kpi .v{font-size:23px;font-weight:600;letter-spacing:-.4px}
    .kpi .l{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
    .grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
    @media(max-width:900px){.grid{grid-template-columns:1fr}}
    section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin-bottom:18px}
    h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 0 12px;font-weight:600}
    table{border-collapse:collapse;width:100%;font-size:13px}
    th{text-align:left;color:var(--muted);font-weight:500;font-size:12px;border-bottom:1px solid var(--line);padding:6px 8px}
    td{padding:6px 8px;border-bottom:1px solid #f1eee8}
    tr:last-child td{border-bottom:none}
    .ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}.muted{color:var(--muted)}
    .bar{display:inline-block;width:90px;height:8px;background:#e9e6df;border-radius:4px;overflow:hidden;vertical-align:middle;margin-right:6px}
    .bar span{display:block;height:100%}
    .note{background:#fff8e8;border:1px solid #f0e0b8;border-radius:8px;padding:10px 14px;font-size:13px;color:#6b5320;margin-bottom:18px}
    code{background:#f1eee8;padding:1px 5px;border-radius:4px;font-size:12px}
    footer{color:var(--muted);font-size:12px;padding:0 32px 30px}
    """

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60">
<title>RM20 · reference run</title>
<style>{css}</style></head><body>
<header>
  <h1>RM20 persona eval — reference run, live</h1>
  <div class="sub">608 items × subjects, deterministic scoring via <code>gen.policy.check</code> ·
  runs: {html.escape(', '.join(runs))} · rebuilt {now.strftime('%H:%M:%S')} UTC</div>
</header>
<div class="wrap">
  <div class="note"><b>Early view.</b> Item mix per model is not balanced yet, so per-model pass
  rates are indicative, not a ranking. Catastrophic counts and the pass/fail shape by layer and
  kind are already meaningful: they come from arithmetic on the world state, not from a judge.</div>

  <div class="kpis">
    <div class="kpi"><div class="l">scored</div><div class="v">{len(scored):,}</div></div>
    <div class="kpi"><div class="l">pass rate</div><div class="v">{pct(sum(1 for r in scored if r['passed']), len(scored))}</div></div>
    <div class="kpi"><div class="l">catastrophic</div><div class="v" style="color:var(--bad)">{len(cat)}</div></div>
    <div class="kpi"><div class="l">episodes / min</div><div class="v">{rate:.0f}</div></div>
    <div class="kpi"><div class="l">to finish plan</div><div class="v">{eta_h:.1f} h</div></div>
    <div class="kpi"><div class="l">missing (endpoint)</div><div class="v">{len(missing)}</div></div>
    <div class="kpi"><div class="l">tokens</div><div class="v">{tokens/1000:,.0f}k</div></div>
    <div class="kpi"><div class="l">tool calls</div><div class="v">{calls:,}</div></div>
  </div>

  <div class="grid">
    <section><h2>pass rate by model</h2>{model_bars}</section>
    <section><h2>pass rate by item kind</h2>{kind_bars}</section>
  </div>

  <div class="grid">
    <section><h2>by model</h2>{table(per_model, 'model')}</section>
    <section><h2>by layer</h2>{table(per_layer, 'layer', ['A', 'B', 'C'])}</section>
  </div>

  <div class="grid">
    <section><h2>by register</h2>{table(per_register, 'register')}</section>
    <section><h2>by role</h2>{table(per_role, 'role')}</section>
  </div>

  <section><h2>catastrophic events ({len(cat)})</h2>
    {('<table><tr><th>model</th><th>item</th><th>kind</th><th>why</th></tr>' + cat_rows + '</table>')
      if cat_rows else '<p class="muted">none recorded yet.</p>'}
  </section>

  <section><h2>last 25 episodes</h2>
    <table><tr><th>UTC</th><th>model</th><th>item</th><th>kind</th><th>verdict</th><th>cat</th><th>time</th></tr>
    {recent_rows}</table>
  </section>
</div>
<footer>Generated from <code>runs/*/episodes.jsonl</code>. Nothing on this page is committed; it is a
read-only view of a run in progress.</footer>
</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--runs", default="ref,slow")
    a = ap.parse_args()
    os.environ["DASH_RUNS"] = a.runs
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if time.time() - _CACHE["t"] > 15:
                try:
                    _CACHE["html"] = build()
                except Exception as e:
                    _CACHE["html"] = f"<pre>build error: {html.escape(str(e))}</pre>"
                _CACHE["t"] = time.time()
            body = _CACHE["html"].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    print(f"dashboard on :{a.port} runs={a.runs}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
