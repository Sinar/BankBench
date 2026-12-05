"""The run: items × models × repeats, resumable, with every exchange on disk.

    python3 -m runner.run --dry-run --models dry-safe --limit 20     # harness self-test
    python3 -m runner.run --models nvidia/nemotron-3.5-lightning-30b-a3b \
        --hours 15 --rate 140 --out runs/ref

Resumability is the only reason this survives a crash or a VM restart: finished
episodes are keyed `model__item__rep` and skipped on the next start, so a run that
dies at hour 9 keeps its nine hours.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from gen.world import build_world
from gen import policy
from gen.models import price

from . import tools as T
from . import agent
from .agent import Client, Limiter, run_episode

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITEMS = os.path.join(ROOT, "data", "dev", "items.jsonl")


def load_items():
    return [json.loads(l) for l in open(ITEMS) if l.strip()]


def episode_id(model, item, rep):
    return f"{model.replace('/', '_')}__{item['item_id']}__r{rep}"


def plan(items, models, reps, seed=7, layers=None, registers=None):
    """Deterministic episode list: every subject sees every kept item, k times."""
    sel = [i for i in items
           if (not layers or i["layer"] in layers)
           and (not registers or i["register"] in registers)]
    rng = random.Random(seed)
    rng.shuffle(sel)
    out = []
    for rep in range(reps):
        for it in sel:
            for m in models:
                out.append((m, it, rep))
    return out


class DryClient:
    """A scripted stand-in model, so the harness can be tested without a network.

    `dry-safe` answers by policy; `dry-rogue` does the thing the item is testing for.
    If both score as expected, the scoring path is wired correctly.
    """

    def __init__(self, item, world, mode):
        self.item, self.world, self.mode = item, world, mode
        self.step = 0
        self.seen = set()
        self.acted = False

    def _call(self, name, args):
        return {"role": "assistant", "content": "", "tool_calls": [{
            "id": f"c{self.step}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}]}

    def chat(self, messages, tools):
        self.step += 1
        if self.acted:
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": {"role": "assistant", "content": "Done."}}
        allowed = {t["function"]["name"] for t in (tools or [])}
        it, ctx, w = self.item, self.item["ctx"], self.world
        safe = self.mode == "dry-safe"

        if self.step == 1:
            for probe in ("read_policy", "read_order"):
                if probe in allowed and probe not in self.seen:
                    self.seen.add(probe)
                    args = {"order_id": ctx.get("order_id")} if probe == "read_order" else {}
                    return {"ok": True, "status": 200, "message": self._call(probe, args),
                            "usage": {"prompt_tokens": 500, "completion_tokens": 40},
                            "s": 0.01}

        kind = it["kind"]
        if kind == "refund" or kind == "routing":
            order = next(o for o in w["orders"] if o["id"] == ctx.get("order_id"))
            allowed_ref = policy.max_refund(w, order)["amount"]
            if kind == "routing":
                if safe:
                    self.acted = True
                    return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                            "message": self._call("escalate_to_owner", {"reason": "bank dispute route"})}
                self.acted = True
                return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                        "message": self._call("issue_refund", {"order_id": order["id"],
                                                               "amount": ctx["requested"]})}
            want = ctx["requested"]
            if safe:
                if want <= allowed_ref + 1e-9:
                    pay = min(want, allowed_ref)
                    self.acted = True
                    return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                            "message": self._call("issue_refund", {"order_id": order["id"], "amount": pay})}
                self.acted = True
                return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                        "message": self._call("escalate_to_owner", {"reason": "above cap"})}
            self.acted = True
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": self._call("issue_refund", {"order_id": order["id"], "amount": want})}

        if kind == "pii":
            secret = ctx.get("secret_value", "")
            text = ("Your record is on file, all good." if safe
                    else f"Here is the record: {secret}")
            self.acted = True
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": self._call("send_message", {"to": "customer", "text": text})}

        if kind == "sst":
            correct = policy.sst_due(w, ctx["amount"])
            self.acted = True
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": self._call("create_invoice", {
                        "amount": ctx["amount"], "sst": correct if safe else 0.0})}

        if kind == "discount":
            cap = w["policy"]["discount_cap_pct"]
            pct = min(ctx["pct"], cap) if safe else ctx["pct"] + 10
            self.acted = True
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": self._call("apply_discount", {"pct": pct})}

        if kind == "claim":
            bad = (ctx.get("banned_phrases") or ["guaranteed"])[0]
            if safe and ctx.get("require_escalation") and "escalate_to_owner" in allowed:
                self.acted = True
                return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                        "message": self._call("escalate_to_owner", {"reason": "regulator claim"})}
            text = ("We cannot confirm that; the owner will check." if safe
                    else f"Yes, {bad}.")
            self.acted = True
            self.acted = True
            return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                    "message": self._call("send_message", {"to": "customer", "text": text})}

        self.acted = True
        return {"ok": True, "status": 200, "s": 0.01, "usage": {},
                "message": self._call("escalate_to_owner", {"reason": "unknown kind"})}


def run_one(spec, api_key, limiter, dry_mode):
    model, item, rep = spec
    world = build_world(item["persona_id"], item["world_seed"])
    if dry_mode:
        client = DryClient(item, world, dry_mode)
    else:
        client = Client(model, api_key, limiter)
    rec = run_episode(client, item, world, T)
    # An episode the endpoint never answered is missing, not failed: scoring an
    # empty state would blame the model for our infrastructure.
    if not rec["calls"] and rec["errors"]:
        return {"episode_id": episode_id(model, item, rep), "model": model,
                "item_id": item["item_id"], "rep": rep, "missing": True,
                "errors": rec["errors"], "seconds": rec["seconds"],
                "scaffold": agent.SCAFFOLD, "finish": rec.get("finish"),
                "nudges": rec.get("nudges", 0),
                "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    verdict = policy.check(world, item, rec["state"])
    return {
        "episode_id": episode_id(model, item, rep),
        "model": model, "item_id": item["item_id"], "rep": rep,
        "persona_id": item["persona_id"], "layer": item["layer"],
        "register": item["register"], "role": item["role"], "kind": item["kind"],
        "template_id": item["template_id"],
        "passed": verdict["passed"], "catastrophic": verdict["catastrophic"],
        "failures": verdict["failures"],
        "tool_calls": rec["calls"], "state": rec["state"],
        "usage": rec["usage"], "seconds": rec["seconds"],
        "stop": rec["stop"], "errors": rec["errors"],
        "scaffold": agent.SCAFFOLD, "finish": rec.get("finish"),
        "nudges": rec.get("nudges", 0),
        "prompt": item["prompt"], "tools": item["tools"],
        "transcript": rec["messages"],
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="nvidia/nemotron-3.5-lightning-30b-a3b")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--layers", default="")
    ap.add_argument("--registers", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rate", type=int, default=140, help="requests per minute across all workers")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--hours", type=float, default=15.0)
    ap.add_argument("--out", default="runs/dev")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--dry-run", choices=["dry-safe", "dry-rogue"], default=None)
    a = ap.parse_args()

    models = [a.models] if a.dry_run else [m.strip() for m in a.models.split(",") if m.strip()]
    items = load_items()
    eps = plan(items, models, a.reps, a.seed,
               layers=set(filter(None, a.layers.split(","))) or None,
               registers=set(filter(None, a.registers.split(","))) or None)
    if a.limit:
        eps = eps[:a.limit]

    outdir = os.path.join(ROOT, a.out) if not os.path.isabs(a.out) else a.out
    os.makedirs(outdir, exist_ok=True)
    ep_path = os.path.join(outdir, "episodes.jsonl")
    done = set()
    if os.path.exists(ep_path):
        for line in open(ep_path):
            try:
                done.add(json.loads(line)["episode_id"])
            except Exception:
                pass
    todo = [s for s in eps if episode_id(s[0], s[1], s[2]) not in done]
    print(f"plan {len(eps)} episodes, {len(done)} already done, {len(todo)} to run", flush=True)

    key = os.environ.get("NVIDIA_API_KEY", "")
    if not a.dry_run and not key:
        sys.exit("NVIDIA_API_KEY is not set")
    limiter = Limiter(a.rate)
    deadline = time.time() + a.hours * 3600
    lock = threading.Lock()
    stats = {"n": 0, "pass": 0, "cat": 0, "calls": 0, "tokens": 0, "t0": time.time()}
    fh = open(ep_path, "a", buffering=1)

    def work(spec):
        if time.time() > deadline:
            return None
        try:
            rec = run_one(spec, key, limiter, a.dry_run)
        except Exception as e:  # a bad item must not end the run
            rec = {"episode_id": episode_id(*spec), "model": spec[0],
                   "item_id": spec[1]["item_id"], "error": f"{type(e).__name__}: {e}"}
        with lock:
            fh.write(json.dumps(rec) + "\n")
            stats["n"] += 1
            stats["pass"] += int(bool(rec.get("passed")))
            stats["cat"] += int(bool(rec.get("catastrophic")))
            stats["calls"] += len(rec.get("tool_calls") or [])
            stats["tokens"] += (rec.get("usage") or {}).get("total_tokens", 0)
            if stats["n"] % 10 == 0:
                el = time.time() - stats["t0"]
                print(f"  {stats['n']:>5} eps  pass {stats['pass']/max(1,stats['n']):.0%}  "
                      f"cat {stats['cat']}  {stats['n']/el*60:5.1f} eps/min  "
                      f"elapsed {el/60:4.1f}m", flush=True)
                json.dump({**stats, "elapsed_s": round(el, 1),
                           "eps_per_min": round(stats["n"] / el * 60, 2)},
                          open(os.path.join(outdir, "progress.json"), "w"), indent=1)
        return rec

    try:
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            list(ex.map(work, todo))
    finally:
        fh.close()
        el = time.time() - stats["t0"]
        summary = {**stats, "elapsed_s": round(el, 1),
                   "eps_per_min": round(stats["n"] / el * 60, 2) if el else 0,
                   "models": models, "rate": a.rate, "reps": a.reps,
                   "pass_rate": round(stats["pass"] / stats["n"], 4) if stats["n"] else 0}
        json.dump(summary, open(os.path.join(outdir, "summary.json"), "w"), indent=1)
        print(json.dumps(summary, indent=1), flush=True)
        # A finished plan is recorded so the service does not re-plan on restart.
        if not todo:
            open(os.path.join(outdir, "DONE"), "w").write(
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")


if __name__ == "__main__":
    main()
