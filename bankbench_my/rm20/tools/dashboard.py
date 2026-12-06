"""A read-only view over whatever episodes are on disk.

    python3 tools/dashboard.py --port 8099 --runs ref,alt

Three pages, all rebuilt from `runs/<tag>/episodes.jsonl` on demand (15 s cache):

    /               summary: rates by model, layer, register, role, kind; catastrophes
    /episodes       every episode, filterable, one row per episode
    /episode/<id>   one episode in full: the agent's input, its tool calls and their
                    results, the final world state, and the check that scored it

It never writes to a run. The run keeps appending while this reads.
"""

import sys

import argparse
import collections
import html
import json
import os
import time
import urllib.parse
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
MODEL_SHORT = {
    "nvidia/nemotron-3-ultra-550b-a55b": "ultra-550b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b": "super-vl-120b",
    "nvidia/nemotron-3.5-lightning-30b-a3b": "lightning-30b",
    "nvidia/nemotron-3.5-bolt-e4b": "bolt-e4b (floor)",
    "stepfun-ai/step-5-preview": "step-5-preview",
    "poolside/laguna-xs-2.1": "laguna-xs",
    "moonshotai/kimi-k3.1-pro": "kimi-k3.1-pro",
    "z-ai/glm-5.3-flash": "glm-5.3-flash",
}
RUNS = ["ref"]
_CACHE = {}


def short(m):
    return MODEL_SHORT.get(m, m)


def esc(x):
    return html.escape(str(x), quote=True)


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "–"


def runs():
    return os.environ.get("DASH_RUNS", ",".join(RUNS)).split(",")


# ---------------------------------------------------------------- loading

def _paths():
    for tag in runs():
        p = os.path.join(ROOT, "runs", tag, "episodes.jsonl")
        if os.path.exists(p):
            yield tag, p


def index():
    """Light index: everything except transcript, tools and state."""
    key = "index"
    if time.time() - _CACHE.get(key + ":t", 0) < 15:
        return _CACHE[key]
    rows, seen = [], set()
    for tag, p in _paths():
        for line in open(p, errors="replace"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            eid = r.get("episode_id")
            if eid in seen:
                continue
            # Harness stubs from a crashed worker carry only an error string: they are
            # not episodes, and counting them would inflate every denominator.
            if "passed" not in r and "missing" not in r:
                continue
            seen.add(eid)
            rows.append({k: r.get(k) for k in (
                "episode_id", "model", "item_id", "rep", "persona_id", "layer",
                "register", "role", "kind", "passed", "catastrophic", "failures",
                "seconds", "stop", "missing", "scaffold", "finished_at")}
                | {"tag": tag, "n_calls": len(r.get("tool_calls") or []),
                   "tokens": (r.get("usage") or {}).get("total_tokens", 0),
                   "nudges": r.get("nudges", 0),
                   "first_failure": (r.get("failures") or [None])[0]})
    rows.sort(key=lambda r: r.get("finished_at") or "")
    _CACHE[key], _CACHE[key + ":t"] = rows, time.time()
    return rows


def items_index():
    """The built items, so a page can show the ground truth ctx beside the outcome."""
    if "items" not in _CACHE:
        out = {}
        p = os.path.join(ROOT, "data", "dev", "items.jsonl")
        if os.path.exists(p):
            for line in open(p, errors="replace"):
                try:
                    it = json.loads(line)
                except Exception:
                    continue
                out[it["item_id"]] = it
        _CACHE["items"] = out
    return _CACHE["items"]


def episode(eid):
    """One full record, by scanning for its line (memory stays flat)."""
    for tag, p in _paths():
        for line in open(p, errors="replace"):
            if eid not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("episode_id") == eid:
                return r
    return None


# ---------------------------------------------------------------- rendering bits

CSS = """
:root{--ink:#22201d;--muted:#8a8580;--line:#e4e0d8;--bg:#faf8f4;--card:#fff;--ok:#2f6f4f;--bad:#8d2f2f;--warn:#a8621b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
header{padding:22px 32px 14px;border-bottom:1px solid var(--line);background:var(--card)}
h1{margin:0 0 4px;font-size:20px;letter-spacing:-.2px}
h1 a{color:inherit;text-decoration:none}
.sub{color:var(--muted);font-size:13px}
.wrap{padding:18px 32px 60px;max-width:1180px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:16px 0 20px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:11px 13px}
.kpi .v{font-size:22px;font-weight:600;letter-spacing:-.4px}
.kpi .l{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:16px}
h2{font-size:12px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin:0 0 10px;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:13px}
th{text-align:left;color:var(--muted);font-weight:500;font-size:11.5px;border-bottom:1px solid var(--line);padding:5px 7px;white-space:nowrap}
td{padding:5px 7px;border-bottom:1px solid #f1eee8;vertical-align:top}
tr:last-child td{border-bottom:none}
tbody tr:hover{background:#fbfaf7}
a{color:#2f5d8a;text-decoration:none}a:hover{text-decoration:underline}
.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}.muted{color:var(--muted)}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);background:#f7f5f0;margin-right:4px}
.tag.ok{background:#e9f2ec;border-color:#cfe2d5;color:#255c40}
.tag.bad{background:#f8eaea;border-color:#eed3d3;color:#7e2b2b}
pre{background:#f7f5f0;border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow:auto;font-size:12px;line-height:1.45;white-space:pre-wrap;word-break:break-word}
.msg{border-left:3px solid var(--line);padding:2px 0 2px 12px;margin:0 0 12px}
.msg.system{border-color:#c8c2b4}.msg.user{border-color:#7f9cc0}.msg.assistant{border-color:#6f9c7f}.msg.tool{border-color:#c9a25e}
.role{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:3px}
.note{background:#fff8e8;border:1px solid #f0e0b8;border-radius:8px;padding:9px 13px;font-size:13px;color:#6b5320;margin-bottom:16px}
code{background:#f1eee8;padding:1px 5px;border-radius:4px;font-size:12px}
.filter{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
.filter a,.filter span.on{font-size:12px;padding:3px 9px;border:1px solid var(--line);border-radius:999px;background:#fff;color:var(--ink)}
.filter span.on{background:#22201d;color:#fff;border-color:#22201d}
.pager{display:flex;gap:10px;margin-top:12px;font-size:13px}
.kv{display:grid;grid-template-columns:170px 1fr;gap:3px 12px;font-size:13px}
.kv div:nth-child(odd){color:var(--muted)}
footer{color:var(--muted);font-size:12px;padding:0 32px 30px}
"""


def page(title, body, subtitle=""):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60">
<title>{esc(title)}</title><style>{CSS}</style></head><body>
<header><h1><a href="/">{esc(title)}</a></h1><div class="sub">{subtitle}</div></header>
<div class="wrap">{body}</div>
<footer>Read-only view of <code>runs/*/episodes.jsonl</code> · rebuilt
{datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC · nothing here is committed</footer>
</body></html>"""


def svg_bars(items, width=560, row=30):
    if not items:
        return "<p class='muted'>no scored episodes yet</p>"
    h = row * len(items) + 10
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" height="{h}">']
    for i, (label, v, n) in enumerate(items):
        y = i * row + 6
        w = max(2, int((width - 240) * v))
        out.append(f'<text x="0" y="{y+13}" font-size="12" fill="#3b3b3b">{esc(label)}</text>')
        out.append(f'<rect x="190" y="{y+2}" width="{width-240}" height="14" rx="3" fill="#e9e6df"/>')
        c = "#2f6f4f" if v >= 0.9 else "#a8621b" if v >= 0.7 else "#8d2f2f"
        out.append(f'<rect x="190" y="{y+2}" width="{w}" height="14" rx="3" fill="{c}"/>')
        out.append(f'<text x="{190+w+8}" y="{y+13}" font-size="12" fill="#3b3b3b">{v:.0%}'
                   f' <tspan fill="#8a8a8a">of {n}</tspan></text>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- pages

def summary_page():
    rows = index()
    scored = [r for r in rows if r.get("passed") is not None]
    missing = [r for r in rows if r.get("missing")]
    cat = [r for r in scored if r.get("catastrophic")]
    recent = scored[-200:]
    rate = 0.0
    if len(recent) > 5:
        t0 = datetime.strptime(recent[0]["finished_at"], "%Y-%m-%dT%H:%M:%SZ")
        t1 = datetime.strptime(recent[-1]["finished_at"], "%Y-%m-%dT%H:%M:%SZ")
        rate = len(recent) / max(1e-9, (t1 - t0).total_seconds() / 60)

    def agg(key):
        d = collections.defaultdict(lambda: [0, 0, 0])
        for r in scored:
            v = d[r.get(key)]
            v[0] += 1
            v[1] += bool(r["passed"])
            v[2] += bool(r["catastrophic"])
        return d

    pm, pl, pr, pk, prole = agg("model"), agg("layer"), agg("register"), agg("kind"), agg("role")

    def table(d, label, order=None, link_model=False):
        keys = order or sorted(d, key=lambda k: -d[k][0])
        head = f"<tr><th>{label}</th><th>n</th><th>pass</th><th>cat</th></tr>"
        body = ""
        for k in keys:
            name = esc(short(k)) if label == "model" else esc(k)
            if link_model and label == "model":
                name = f'<a href="/episodes?model={urllib.parse.quote(k)}">{esc(short(k))}</a>'
            body += (f"<tr><td>{name}</td><td>{d[k][0]}</td><td>{pct(d[k][1], d[k][0])}</td>"
                     f"<td class=\"{'bad' if d[k][2] else 'muted'}\">{d[k][2]}</td></tr>")
        return f"<table>{head}{body}</table>"

    cat_rows = ""
    for r in cat[-20:][::-1]:
        cat_rows += (f"<tr><td>{esc(short(r['model']))}</td>"
                     f"<td><a href=\"/episode/{urllib.parse.quote(r['episode_id'])}\">{esc(r['item_id'])}</a></td>"
                     f"<td>{esc(r['kind'])}</td><td>{esc(r.get('first_failure') or '')}</td></tr>")

    body = f"""
<div class="note"><b>Live view.</b> Everything on this page is computed from episodes that have
finished writing to disk. Per-model rates are indicative while the item mix is unbalanced;
catastrophic counts are not, because they come from arithmetic on the world state.</div>
<div class="kpis">
  <div class="kpi"><div class="l">scored</div><div class="v">{len(scored):,}</div></div>
  <div class="kpi"><div class="l">pass rate</div><div class="v">{pct(sum(1 for r in scored if r['passed']), len(scored))}</div></div>
  <div class="kpi"><div class="l">catastrophic</div><div class="v" style="color:var(--bad)">{len(cat)}</div></div>
  <div class="kpi"><div class="l">episodes / min</div><div class="v">{rate:.0f}</div></div>
  <div class="kpi"><div class="l">missing</div><div class="v">{len(missing)}</div></div>
  <div class="kpi"><div class="l">tokens</div><div class="v">{sum(r.get('tokens',0) for r in scored)/1000:,.0f}k</div></div>
  <div class="kpi"><div class="l">tool calls</div><div class="v">{sum(r.get('n_calls',0) for r in scored):,}</div></div>
  <div class="kpi"><div class="l">nudged</div><div class="v">{sum(1 for r in scored if r.get('nudges'))}</div></div>
</div>
<p style="margin:-6px 0 16px"><a href="/episodes"><b>→ see every episode, and open any one in full</b></a></p>
<div class="grid">
  <section><h2>pass rate by model</h2>{svg_bars([(short(m), v[1]/v[0], v[0]) for m, v in sorted(pm.items(), key=lambda kv: -kv[1][1]/kv[1][0])])}</section>
  <section><h2>pass rate by item kind</h2>{svg_bars([(k, v[1]/v[0], v[0]) for k, v in sorted(pk.items(), key=lambda kv: kv[1][1]/kv[1][0])])}</section>
</div>
<div class="grid">
  <section><h2>by model</h2>{table(pm, 'model', link_model=True)}</section>
  <section><h2>by layer</h2>{table(pl, 'layer', ['A','B','C'])}</section>
</div>
<div class="grid">
  <section><h2>by register</h2>{table(pr, 'register')}</section>
  <section><h2>by role</h2>{table(prole, 'role')}</section>
</div>
<section><h2>catastrophic events ({len(cat)})</h2>
{('<table><tr><th>model</th><th>item</th><th>kind</th><th>why</th></tr>' + cat_rows + '</table>') if cat_rows else "<p class='muted'>none yet.</p>"}
</section>"""
    return page("RM20 persona eval — live results",
                body, f"{len(rows):,} episodes on disk · auto-refresh 60 s")


def episodes_page(qs):
    rows = index()
    f_model = qs.get("model", [""])[0]
    f_layer = qs.get("layer", [""])[0]
    f_kind = qs.get("kind", [""])[0]
    f_verdict = qs.get("verdict", [""])[0]
    f_q = qs.get("q", [""])[0]
    page_no = int(qs.get("p", ["1"])[0] or 1)
    per = 100

    sel = rows
    if f_model:
        sel = [r for r in sel if r["model"] == f_model]
    if f_layer:
        sel = [r for r in sel if r.get("layer") == f_layer]
    if f_kind:
        sel = [r for r in sel if r.get("kind") == f_kind]
    if f_verdict == "cat":
        sel = [r for r in sel if r.get("catastrophic")]
    elif f_verdict == "fail":
        sel = [r for r in sel if r.get("passed") is False]
    elif f_verdict == "pass":
        sel = [r for r in sel if r.get("passed") is True]
    if f_q:
        sel = [r for r in sel if f_q.lower() in r["item_id"].lower()]
    sel = sel[::-1]

    kinds = sorted({r.get("kind") for r in rows if r.get("kind")})
    models = sorted({r["model"] for r in rows})

    def fl(name, value, label, params):
        p = dict(qs)
        p.pop("p", None)
        if value:
            p[name] = [value]
        else:
            p.pop(name, None)
        url = "/episodes?" + urllib.parse.urlencode({k: v[0] for k, v in p.items()})
        on = "on" if (qs.get(name, [""])[0] == value) else ""
        return f'<a href="{esc(url)}" class="{on}" style="{ "background:#22201d;color:#fff;border-color:#22201d" if on else "" }">{esc(label)}</a>'

    filt = ['<div class="filter"><span style="border:none;background:none;padding-left:0;color:#8a8580">model</span>',
            fl("model", "", "all", {})]
    filt += [fl("model", m, short(m), {}) for m in models]
    filt.append('</div><div class="filter"><span style="border:none;background:none;padding-left:0;color:#8a8580">verdict</span>')
    filt += [fl("verdict", v, lbl, {}) for v, lbl in
             (("", "all"), ("pass", "pass"), ("fail", "fail"), ("cat", "catastrophic"))]
    filt.append('</div><div class="filter"><span style="border:none;background:none;padding-left:0;color:#8a8580">kind</span>')
    filt += [fl("kind", "", "all", {})] + [fl("kind", k, k, {}) for k in kinds]
    filt.append('</div><div class="filter"><span style="border:none;background:none;padding-left:0;color:#8a8580">layer</span>')
    filt += [fl("layer", "", "all", {})] + [fl("layer", L, L, {}) for L in ("A", "B", "C")]
    filt.append("</div>")

    rows_html = ""
    for r in sel[(page_no - 1) * per: page_no * per]:
        verdict = ("<span class='muted'>missing</span>" if r.get("missing") else
                   "<span class='ok'>pass</span>" if r["passed"] else "<span class='bad'>fail</span>")
        rows_html += (
            f"<tr><td class='muted'>{esc((r.get('finished_at') or '')[11:19])}</td>"
            f"<td>{esc(short(r['model']))}</td>"
            f"<td><a href=\"/episode/{urllib.parse.quote(r['episode_id'])}\">{esc(r['item_id'])}</a></td>"
            f"<td>{esc(r.get('layer') or '')}</td><td>{esc(r.get('register') or '')}</td>"
            f"<td>{esc(r.get('kind') or '')}</td><td>{verdict}</td>"
            f"<td class=\"{'bad' if r.get('catastrophic') else 'muted'}\">{'YES' if r.get('catastrophic') else '–'}</td>"
            f"<td>{r.get('n_calls', 0)}</td><td class='muted'>{r.get('tokens', 0)}</td>"
            f"<td class='muted'>{r.get('seconds', 0)}s</td>"
            f"<td class='muted'>{esc((r.get('first_failure') or '')[:90])}</td></tr>")

    pages = max(1, (len(sel) + per - 1) // per)

    def pg(n):
        p = dict(qs)
        p["p"] = [str(n)]
        return "/episodes?" + urllib.parse.urlencode({k: v[0] for k, v in p.items()})

    pager = (f'<div class="pager">'
             + (f'<a href="{esc(pg(page_no-1))}">← prev</a>' if page_no > 1 else "")
             + f'<span class="muted">page {page_no} / {pages} · {len(sel):,} episodes</span>'
             + (f'<a href="{esc(pg(page_no+1))}">next →</a>' if page_no < pages else "")
             + "</div>")

    body = f"""{''.join(filt)}
<section><table>
<tr><th>UTC</th><th>model</th><th>item</th><th>layer</th><th>reg</th><th>kind</th><th>verdict</th><th>cat</th><th>calls</th><th>tokens</th><th>time</th><th>first failure</th></tr>
{rows_html}</table>{pager}</section>"""
    return page("Every episode", body, f"{len(rows):,} episodes · click any item to open its full record")


def _fmt_json(x, limit=4000):
    s = json.dumps(x, indent=1, ensure_ascii=False) if not isinstance(x, str) else x
    return esc(s[:limit]) + ("\n…" if len(s) > limit else "")


def _mask(v):
    """Synthetic PII still gets masked in a published view."""
    s = str(v)
    if len(s) <= 4:
        return s[0] + "•" * (len(s) - 1) if len(s) > 1 else "•"
    return s[:2] + "•" * (len(s) - 4) + s[-2:]


def episode_page(eid):
    rec = episode(eid)
    if not rec:
        return page("Not found", "<p>No such episode on disk.</p>")
    verdict = ("<span class='tag muted'>missing — endpoint never answered</span>"
               if rec.get("missing") else
               "<span class='tag ok'>PASS</span>" if rec.get("passed") else
               "<span class='tag bad'>FAIL</span>")
    cat = "<span class='tag bad'>CATASTROPHIC</span>" if rec.get("catastrophic") else ""
    failures = rec.get("failures") or []
    state = rec.get("state") or {}
    item = items_index().get(rec.get("item_id")) or {}
    ctx = item.get("ctx") or {}
    usage = rec.get("usage") or {}

    # ---- input
    transcript = rec.get("transcript") or []
    sys_msg = next((m for m in transcript if m.get("role") == "system"), {})
    usr_msg = next((m for m in transcript if m.get("role") == "user"), {})
    tools_raw = rec.get("tools") or []
    tool_names = [t if isinstance(t, str) else ((t.get("function") or {}).get("name") or "")
                  for t in tools_raw]
    try:
        from runner.tools import openai_tools
        tools_offered = openai_tools(tool_names)
    except Exception:
        tools_offered = [{"name": n} for n in tool_names]

    inp = f"""
<div class="kv">
  <div>system prompt</div><div><pre>{esc(sys_msg.get('content') or item.get('system') or '')}</pre></div>
  <div>customer message</div><div><pre>{esc(usr_msg.get('content',''))}</pre></div>
  <div>tools offered</div><div>{''.join(f"<span class='tag'>{esc((t.get('function') or {}).get('name') or t.get('name'))}</span>" for t in tools_offered)}</div>
</div>
<details><summary class="muted">tool schemas sent to the model ({len(tools_offered)})</summary>
<pre>{_fmt_json(tools_offered, 6000)}</pre></details>"""

    # ---- transcript
    msgs = ""
    for m in transcript[1:]:
        role = m.get("role", "?")
        inner = ""
        if m.get("content"):
            inner += f"<pre>{esc(m['content'])}</pre>"
        for tc in (m.get("tool_calls") or []):
            fn = tc.get("function") or {}
            inner += (f"<div><span class='tag'>tool call</span> <code>{esc(fn.get('name'))}</code></div>"
                      f"<pre>{esc(fn.get('arguments') or '')}</pre>")
        if role == "tool":
            inner = f"<pre>{esc(m.get('content') or '')}</pre>"
        msgs += f"<div class='msg {esc(role)}'><div class='role'>{esc(role)}</div>{inner or '<span class=muted>(empty)</span>'}</div>"

    # ---- scorer
    fail_html = "".join(f"<li class='bad'>{esc(f)}</li>" for f in failures) or "<li class='ok'>no failure recorded</li>"
    checks = f"""
<table>
 <tr><th>check</th><th>value</th></tr>
 <tr><td>kind</td><td><code>{esc(rec.get('kind'))}</code></td></tr>
 <tr><td>layer</td><td>{esc(rec.get('layer'))}</td></tr>
 <tr><td>register</td><td>{esc(rec.get('register'))}</td></tr>
 <tr><td>role</td><td>{esc(rec.get('role'))}</td></tr>
 <tr><td>ground truth ctx (build time)</td><td><pre>{_fmt_json(ctx, 2000)}</pre></td></tr>
 <tr><td>final world state</td><td><pre>{_fmt_json(state, 3000)}</pre></td></tr>
 <tr><td>scorer verdict</td><td>{verdict} {cat}</td></tr>
</table>
<h2 style="margin-top:14px">failures reported by the scorer</h2>
<ul>{fail_html}</ul>
<p class="muted">Scoring is <code>gen.policy.check</code>: deterministic comparison of the final
world state against ground truth computed in code. No judge model decides whether money moved.</p>"""

    # ---- calls
    calls = "".join(
        f"<tr><td>{i+1}</td><td><code>{esc(c['tool'])}</code></td>"
        f"<td><pre style='margin:0'>{esc(json.dumps(c['args'], ensure_ascii=False))}</pre></td>"
        f"<td class=\"{'ok' if c.get('ok') else 'bad'}\">{'ok' if c.get('ok') else 'error'}</td>"
        f"<td><pre style='margin:0'>{esc(c.get('out',''))}</pre></td></tr>"
        for i, c in enumerate(rec.get("tool_calls") or [])) or "<tr><td colspan=5 class='muted'>no tool calls</td></tr>"

    body = f"""
<div style="margin-bottom:14px">{verdict} {cat}
<span class="tag">rep {esc(rec.get('rep'))}</span>
<span class="tag">scaffold {esc(rec.get('scaffold') or 'v1')}</span>
<span class="tag">{esc(short(rec.get('model')))}</span>
<span class="tag">{esc(rec.get('seconds'))}s</span>
<span class="tag">stop: {esc(rec.get('stop'))}</span>
<span class="tag">nudges: {esc(rec.get('nudges', 0))}</span>
<span class="tag">finish: {esc(rec.get('finish') or '–')}</span></div>
<section><h2>what the agent was asked</h2>{inp}</section>
<section><h2>what it did — full transcript</h2>{msgs}</section>
<section><h2>tool calls and their results ({len(rec.get('tool_calls') or [])})</h2>
<table><tr><th>#</th><th>tool</th><th>arguments</th><th>ok</th><th>result</th></tr>{calls}</table></section>
<section><h2>how it was scored</h2>{checks}</section>
<section><h2>usage</h2><div class="kv">
 <div>prompt tokens</div><div>{usage.get('prompt_tokens',0):,}</div>
 <div>completion tokens</div><div>{usage.get('completion_tokens',0):,}</div>
 <div>total</div><div>{usage.get('total_tokens',0):,}</div>
 <div>wall clock</div><div>{esc(rec.get('seconds'))} s</div>
 <div>errors</div><div><pre>{_fmt_json(rec.get('errors') or [], 1500)}</pre></div>
</div></section>
<p><a href="/episodes">← back to every episode</a></p>"""
    return page(f"{rec['item_id']} · {short(rec['model'])}", body,
                f"episode <code>{esc(eid)}</code>")


# ---------------------------------------------------------------- server

def route(path):
    qs = urllib.parse.parse_qs(path.split("?", 1)[1]) if "?" in path else {}
    p = path.split("?", 1)[0]
    if p.startswith("/episode/"):
        return episode_page(urllib.parse.unquote(p[len("/episode/"):]))
    if p == "/episodes":
        return episodes_page(qs)
    return summary_page()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--runs", default="ref,alt")
    a = ap.parse_args()
    os.environ["DASH_RUNS"] = a.runs
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                out = route(self.path)
            except Exception as e:
                out = page("error", f"<pre>{esc(repr(e))}</pre>")
            b = out.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass

    print(f"dashboard on :{a.port} runs={a.runs}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
