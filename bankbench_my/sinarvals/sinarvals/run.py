"""Run an eval: plan, resume, pace, and never confuse 'missing' with 'wrong'.

    python3 -m sinarvals.run --eval evals/demo_refund --dry-run safe
    python3 -m sinarvals.run --eval evals/demo_refund --models a,b --reps 3 --rate 60

Design rules that came out of the RM20 study and are not negotiable:
  * one shared rate limiter, because the endpoint ceiling is per key, not per model;
  * resume by (model, item, rep), appending one line per episode;
  * an episode the endpoint never answered is written as `missing` and excluded
    from every denominator, never scored as a failure;
  * the run writes DONE only when the plan is exhausted, so a watcher can wait.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import agent as agent_mod
from . import spec as spec_mod


class _StandInClient:
    """Adapts a scripted actor with chat(messages, tools) to the runner's client."""

    def __init__(self, inner, name):
        self.inner = inner
        self.model = f"standin:{name}"

    def chat(self, messages, tools, temperature=0.0):
        return self.inner.chat(messages, tools)


def dry_episode(spec, name, item):
    if getattr(spec, "stand_in_client", None):
        inner = spec.stand_in_client(name, item)
        return agent_mod.run_episode(spec, _StandInClient(inner, name), item)
    return agent_mod.run_stand_in(spec, name, item)


def plan_items(spec, limit=0):
    items = spec.items()
    return items[:limit] if limit else items


def load_done(path):
    done = set()
    if not os.path.exists(path):
        return done
    with open(path) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("missing"):
                continue
            done.add(f"{r['model']}__{r['item_id']}__{r.get('rep', 1)}")
    return done


def append(path, rec, lock):
    with lock:
        with open(path, "a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--models", default="")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rate", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--hours", type=float, default=0, help="stop after this many hours")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", default="", help="run a stand-in instead of a model")
    ap.add_argument("--plan", action="store_true")
    args = ap.parse_args(argv)

    spec = spec_mod.load(args.eval)
    items = plan_items(spec, args.limit)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if args.dry_run:
        models = [f"standin:{args.dry_run}"]
        args.reps = 1
    if not models:
        raise SystemExit("--models or --dry-run is required")

    os.makedirs(args.out, exist_ok=True)
    log = os.path.join(args.out, "episodes.jsonl")
    if os.path.exists(os.path.join(args.out, "DONE")):
        os.remove(os.path.join(args.out, "DONE"))

    jobs = [(m, it, rep) for m in models for it in items for rep in range(1, args.reps + 1)]
    done = load_done(log)
    todo = [j for j in jobs if f"{j[0]}__{j[1]['item_id']}__{j[2]}" not in done]

    print(f"eval {spec.name} v{spec.version} · spec {spec.spec_hash[:12]} · "
          f"{len(items)} items × {len(models)} models × {args.reps} reps "
          f"= {len(jobs)} planned, {len(todo)} to run")

    if args.plan:
        return 0

    key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("SINARVALS_KEY")
    if not args.dry_run and not key:
        raise SystemExit("set NVIDIA_API_KEY (or SINARVALS_KEY) in the environment")
    limiter = agent_mod.Limiter(args.rate)
    clients = {m: agent_mod.Client(m, key or "", limiter) for m in models}
    lock = threading.Lock()
    t0 = time.time()
    deadline = t0 + args.hours * 3600 if args.hours else None
    written = [0]

    def one(job):
        model, item, rep = job
        if deadline and time.time() > deadline:
            return None
        try:
            return _one(job)
        except Exception as exc:
            # An instrument failure is not a model failure: record it as unmeasured.
            rec = {"id": f"{model}__{item['item_id']}", "model": model,
                   "item_id": item["item_id"], "rep": rep, "missing": True,
                   "instrument_error": f"{type(exc).__name__}: {exc}", "eval": spec.name}
            append(log, rec, lock)
            written[0] += 1
            return rec

    def _one(job):
        model, item, rep = job
        if args.dry_run:
            rec = dry_episode(spec, args.dry_run, item)
        else:
            rec = agent_mod.run_episode(spec, clients[model], item)
            if not rec["calls"] and rec["stop"] != "final" and rec["errors"]:
                # The endpoint never answered: say so, do not score it as a failure.
                rec = {**rec, "missing": True}
        rec["rep"] = rep
        append(log, rec, lock)
        written[0] += 1
        if written[0] % 10 == 0:
            el = time.time() - t0
            print(f"  {written[0]}/{len(todo)} · {written[0] / max(el, 1e-9) * 60:.1f}/min",
                  flush=True)
        return rec

    errors = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(one, j): j for j in todo}
        for f in as_completed(futs):
            try:
                f.result()
            except Exception as exc:  # one bad item must not end a 15-hour run
                errors += 1
                print(f"  worker error: {type(exc).__name__}: {exc}", file=sys.stderr)

    el = time.time() - t0
    with open(os.path.join(args.out, "progress.json"), "w") as fh:
        json.dump({"eval": spec.name, "spec_hash": spec.spec_hash, "n": written[0],
                   "planned": len(jobs), "elapsed_s": round(el, 1),
                   "eps_per_min": round(written[0] / max(el, 1e-9) * 60, 2),
                   "worker_errors": errors, "scaffold": agent_mod.SCAFFOLD}, fh, indent=1)
    open(os.path.join(args.out, "DONE"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    print(f"done: {written[0]} episodes in {el / 60:.1f} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
