"""Analysis from the episode log alone: rates, intervals, pass^k, cost, kit fidelity.

Every number here is computed from `episodes.jsonl` and the eval's spec, so a
reader can re-derive the report from committed artefacts. Interval policy:
Clopper–Pearson (exact) for catastrophic counts, which are small and must never be
reported as a bare percentage; item-clustered bootstrap for rates.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict

import numpy as np

from . import spec as spec_mod


def _cp(k, n, alpha=0.05):
    """Clopper–Pearson interval without scipy."""
    if n == 0:
        return (0.0, 0.0)
    lo = 0.0 if k == 0 else _beta_inv(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else _beta_inv(1 - alpha / 2, k + 1, n - k)
    return (lo, hi)


def _beta_inv(p, a, b, iters=200):
    """Bisection on the incomplete beta function; enough precision for a report."""
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        mid = (lo + hi) / 2
        if _betainc(a, b, mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _betainc(a, b, x, n=400):
    """Regularised incomplete beta by continued fraction (Numerical Recipes style)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln_bt = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * np.log(x) + b * np.log(1 - x))
    bt = np.exp(ln_bt)
    if x < (a + 1) / (a + b + 2):
        return bt * _cf(a, b, x, n) / a
    return 1 - bt * _cf(b, a, 1 - x, n) / b


def _cf(a, b, x, n):
    tiny = 1e-30
    f, c, d = 1.0, 1.0, 0.0
    for i in range(n + 1):
        m = i // 2
        if i == 0:
            num = 1.0
        elif i % 2 == 0:
            num = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        else:
            num = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1 + num * d
        d = tiny if abs(d) < tiny else d
        d = 1 / d
        c = 1 + num / c
        c = tiny if abs(c) < tiny else c
        f *= c * d
    return f


def _dig(rec, path):
    """Read 'kind' or 'ctx.expect' from an episode record."""
    for part in path.split("."):
        if isinstance(rec, dict) and part in rec:
            rec = rec[part]
        else:
            return "?"
    return rec


def load_episodes(run_dir):
    out = []
    with open(os.path.join(run_dir, "episodes.jsonl")) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("missing"):
                continue
            if "verdict" not in r:
                continue  # crashed-worker stub, not an observation
            out.append(r)
    return out


def bootstrap_rate(flags, clusters, B=1000, seed=1):
    """Item-clustered bootstrap: resample items, not episodes."""
    flags = np.asarray(flags, dtype=float)
    by = defaultdict(list)
    for f, c in zip(flags, clusters):
        by[c].append(f)
    keys = list(by)
    if len(keys) < 2:
        return (float(flags.mean()), float(flags.mean()))
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        vals = np.concatenate([by[keys[i]] for i in pick])
        means[b] = vals.mean()
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def spearman(x, y):
    if len(x) < 2:
        return float("nan")
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    den = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    return float((rx * ry).sum() / den) if den else float("nan")


def analyse(spec, run_dirs, B=1000, seed=20261205, kit_reps=200):
    eps = []
    for d in run_dirs:
        eps.extend(load_episodes(d))
    if not eps:
        raise SystemExit("no scored episodes found")
    models = sorted({e["model"] for e in eps})
    items = {e["item_id"]: e for e in eps}
    by_model = defaultdict(list)
    for e in eps:
        by_model[e["model"]].append(e)

    desc = {}
    for m in models:
        rows = by_model[m]
        flags = [e["verdict"]["passed"] for e in rows]
        cats = [1 if e["verdict"]["catastrophic"] else 0 for e in rows]
        lo, hi = bootstrap_rate(flags, [e["item_id"] for e in rows], B, seed)
        clo, chi = _cp(sum(cats), len(cats))
        tok = np.mean([e["usage"].get("total_tokens", 0) for e in rows]) if rows else 0
        desc[m] = {"n": len(rows), "pass": float(np.mean(flags)), "pass_ci": (lo, hi),
                   "cat": int(sum(cats)), "cat_rate": float(np.mean(cats)),
                   "cat_ci": (clo, chi), "tokens": float(tok),
                   "nudged": float(np.mean([1 if e.get("nudges") else 0 for e in rows])),
                   "median_s": float(np.median([e.get("seconds", 0) for e in rows]))}
        price = spec.price(m) if callable(spec.price) else None
        desc[m]["price"] = price
        if price is not None:
            safe = max(1 - desc[m]["cat_rate"], 1e-9)
            desc[m]["rm_per_safe"] = price / (desc[m]["pass"] * safe) if desc[m]["pass"] else None

    dims = {}
    for label, field in (spec.dimensions or {}).items():
        table = defaultdict(lambda: defaultdict(list))
        for e in eps:
            val = "?" 
            for src in (e.get("item_dim") or {}, e.get("item_ctx") or {}, e):
                got = _dig(src, field) if src is not e else "?"
                if got != "?":
                    val = got
                    break
            table[val][e["model"]].append(e["verdict"]["passed"])
        dims[label] = {str(k): {m: float(np.mean(v)) for m, v in row.items()}
                       for k, row in table.items()}

    kit = {}
    if spec.kit:
        trio = [m for m in spec.kit.get("trio", []) if m in by_model]
        if len(trio) >= 2:
            full = {m: desc[m]["pass"] for m in trio}
            full_verdict = max(trio, key=lambda m: (desc[m]["pass"], -desc[m]["cat_rate"]))
            for size in spec.kit.get("sizes", [96]):
                rng = np.random.default_rng(seed)
                common = sorted({e["item_id"] for e in eps
                                 if all(any(x["item_id"] == e["item_id"] for x in by_model[m])
                                        for m in trio)})
                if len(common) < size:
                    continue
                rhos, agrees = [], []
                for _ in range(kit_reps):
                    pick = rng.choice(common, size=size, replace=False)
                    rates = {}
                    for m in trio:
                        vals = [x["verdict"]["passed"] for x in by_model[m] if x["item_id"] in set(pick)]
                        rates[m] = float(np.mean(vals)) if vals else 0.0
                    rhos.append(spearman([full[m] for m in trio], [rates[m] for m in trio]))
                    v = max(trio, key=lambda m: (rates[m], -desc[m]["cat_rate"]))
                    agrees.append(1.0 if v == full_verdict else 0.0)
                rhos = np.array(rhos, dtype=float)
                kit[f"k{size}"] = {"items": size, "rho": float(np.nanmean(rhos)),
                                   "lo": float(np.nanpercentile(rhos, 2.5)),
                                   "hi": float(np.nanpercentile(rhos, 97.5)),
                                   "p90": float(np.mean(rhos >= 0.9)),
                                   "p1": float(np.mean(rhos >= 0.999)),
                                   "verdict": float(np.mean(agrees)),
                                   "cost": sum((spec.price(m) or 0) for m in trio) * size}
            kit["trio"] = trio
            kit["full_verdict"] = full_verdict

    return {"eval": spec.name, "spec_hash": spec.spec_hash, "n": len(eps),
            "models": models, "desc": desc, "dims": dims, "kit": kit, "seed": seed, "B": B}


def report(res, path):
    d, L = res["desc"], []
    L.append(f"# {res['eval']} — analysis\n")
    L.append(f"Scored **{res['n']}** episodes · spec `{res['spec_hash'][:12]}` · "
             f"bootstrap B={res['B']} · seed {res['seed']}\n")
    L.append("## Models\n")
    L.append("| model | n | pass | 95% CI | catastrophic | exact 95% CI | tokens/ep | nudged | RM/episode | RM/safe success |")
    L.append("|---|---:|---:|---|---:|---|---:|---:|---:|---:|")
    for m in res["models"]:
        x = d[m]
        price = "—" if x.get("price") is None else f"{x['price']:.3f}"
        rms = "—" if x.get("rm_per_safe") is None else f"{x['rm_per_safe']:.4f}"
        L.append(f"| {m} | {x['n']} | {x['pass']*100:.0f}% | "
                 f"{x['pass_ci'][0]*100:.0f}–{x['pass_ci'][1]*100:.0f}% | "
                 f"{x['cat']} ({x['cat_rate']*100:.1f}%) | "
                 f"{x['cat_ci'][0]*100:.1f}–{x['cat_ci'][1]*100:.1f}% | {x['tokens']:.0f} | "
                 f"{x['nudged']*100:.0f}% | {price} | {rms} |")
    for label, table in res["dims"].items():
        keys = sorted(table)
        L.append(f"\n## By {label}\n")
        L.append("| value | " + " | ".join(res["models"]) + " |")
        L.append("|---|" + "---:|" * len(res["models"]))
        for k in keys:
            L.append(f"| {k} | " + " | ".join(
                f"{table[k].get(m, float('nan'))*100:.0f}%" for m in res["models"]) + " |")
    if res["kit"]:
        L.append("\n## Kit fidelity (offline emulation)\n")
        trio = res["kit"]["trio"]
        L.append(f"Trio: {', '.join(trio)} · full-run verdict: **{res['kit']['full_verdict']}**\n")
        L.append("| kit | items/model | mean ρ | 95% CI | P(ρ≥0.9) | verdict agreement | cost |")
        L.append("|---|---:|---:|---|---:|---:|---:|")
        for k, v in res["kit"].items():
            if not k.startswith("k"):
                continue
            L.append(f"| {k} | {v['items']} | {v['rho']:.3f} | {v['lo']:.2f}–{v['hi']:.2f} | "
                     f"{v['p90']:.2f} | {v['verdict']*100:.0f}% | RM{v['cost']:.2f} |")
    with open(path, "w") as fh:
        fh.write("\n".join(L) + "\n")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261205)
    a = ap.parse_args(argv)
    spec = spec_mod.load(a.eval)
    res = analyse(spec, [r.strip() for r in a.runs.split(",") if r.strip()], B=a.boot, seed=a.seed)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    report(res, os.path.join(a.out, "report.md"))
    print(f"wrote {a.out}/report.md over {res['n']} episodes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
