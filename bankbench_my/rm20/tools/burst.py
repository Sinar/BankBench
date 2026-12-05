"""Measure what the NVIDIA hosted endpoint actually allows, before promising a run size.

Three phases, all against the same model, all timed:

  1. latency   -- 12 sequential calls, so the run's per-episode cost in seconds is known
  2. ramp      -- concurrency 1, 2, 4, 8, 16 for a fixed number of calls each; the
                  highest level with zero 429s is the working ceiling
  3. sustained -- 90 s at the ceiling, which gives the achieved RPM rather than the
                  advertised one

Everything is printed as JSON on one line at the end, plus a human table. No key is
ever printed; the script reads NVIDIA_API_KEY from the environment.

    NVIDIA_API_KEY=... python3 tools/burst.py --model nvidia/nemotron-3.5-lightning-30b-a3b
"""

import argparse
import json
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = "https://integrate.api.nvidia.com/v1/chat/completions"
KEY = os.environ.get("NVIDIA_API_KEY", "")
PROMPT = [{"role": "user", "content": "Reply with the single word: ready"}]


def call(model, max_tokens=32, timeout=90):
    """One request. Returns (status, seconds, headers, body-snippet)."""
    body = json.dumps({
        "model": model,
        "messages": PROMPT,
        "max_tokens": max_tokens,
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(BASE, data=body, headers={
        "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            dt = time.time() - t0
            try:
                j = json.loads(raw)
                txt = (j.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                usage = j.get("usage", {})
            except Exception:
                txt, usage = "", {}
            return r.status, dt, dict(r.headers), {"len": len(raw), "text": txt[:40], "usage": usage}
    except urllib.error.HTTPError as e:
        dt = time.time() - t0
        try:
            snippet = e.read()[:300].decode(errors="replace")
        except Exception:
            snippet = ""
        return e.code, dt, dict(e.headers or {}), {"body": snippet}
    except Exception as e:  # timeout, DNS, reset
        return -1, time.time() - t0, {}, {"error": type(e).__name__}


def summarise(label, results):
    codes = [r[0] for r in results]
    times = [r[1] for r in results]
    ok = sum(1 for c in codes if c == 200)
    rate = sum(1 for c in codes if c == 429)
    err = len(codes) - ok - rate
    p50 = statistics.median(times) if times else 0
    print(f"  {label:<16} n={len(results):<4} 200={ok:<4} 429={rate:<3} err={err:<3} "
          f"p50={p50:5.2f}s max={max(times) if times else 0:5.2f}s", flush=True)
    return {"n": len(results), "ok": ok, "rate_limited": rate, "errors": err,
            "p50_s": round(p50, 2), "max_s": round(max(times), 2) if times else 0}


def parallel(model, concurrency, n_calls):
    """Fire n_calls over `concurrency` threads. Returns list of (status, secs, hdrs, extra)."""
    out = []
    lock = threading.Lock()
    todo = list(range(n_calls))

    def worker():
        while True:
            with lock:
                if not todo:
                    return
                todo.pop()
            r = call(model)
            with lock:
                out.append(r)

    ts = [threading.Thread(target=worker) for _ in range(concurrency)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


def paced(model, rpm, seconds, workers=None):
    """Fire at a target rate for `seconds` using a shared slot clock.

    A serial loop is latency-bound (~1/latency calls per second), so the rate is
    enforced by a slot clock that several threads take turns acquiring: one slot
    every 60/rpm seconds, however long an individual call takes.
    """
    interval = 60.0 / rpm
    workers = workers or max(4, int(rpm * 1.2 / 60) + 2)
    out, lock = [], threading.Lock()
    t_end = time.time() + seconds
    state = {"next": time.time()}

    def take_slot():
        with lock:
            now = time.time()
            if now < state["next"]:
                wait = state["next"] - now
            else:
                wait = 0
                state["next"] = now + interval
            if wait == 0:
                state["next"] = max(state["next"], now) + interval
        if wait:
            time.sleep(wait)
        return time.time() < t_end

    def worker():
        while True:
            if not take_slot():
                return
            r = call(model)
            with lock:
                out.append(r)

    ts = [threading.Thread(target=worker) for _ in range(workers)]
    t0 = time.time()
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="nvidia/nemotron-3.5-lightning-30b-a3b")
    ap.add_argument("--seq", type=int, default=12)
    ap.add_argument("--per-level", type=int, default=24)
    ap.add_argument("--sustain-seconds", type=float, default=20)
    ap.add_argument("--only-paced", action="store_true")
    ap.add_argument("--max-rpm", type=int, default=600)
    args = ap.parse_args()
    if not KEY:
        sys.exit("NVIDIA_API_KEY is not set")

    report = {"model": args.model, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    if args.only_paced:
        ladder, best = {}, 0
        print(f"paced ladder only, {args.sustain_seconds:g}s per rung", flush=True)
        for rpm in (120, 240, 360, 480, 600):
            res, spent = paced(args.model, rpm, args.sustain_seconds)
            row = summarise(f"{rpm} rpm", res)
            row["achieved_rpm"] = round(60 * row["ok"] / spent, 1) if spent else 0
            ladder[str(rpm)] = row
            if row["rate_limited"] == 0 and row["errors"] == 0:
                best = rpm
        print(json.dumps({"clean_rpm": best, "paced": ladder}, indent=2))
        return

    print("phase 1: latency (sequential)", flush=True)
    seq = [call(args.model) for _ in range(args.seq)]
    hdrs = seq[0][2]
    rl_headers = {k: v for k, v in hdrs.items() if any(s in k.lower() for s in
                   ("rate", "limit", "quota", "reset", "retry", "remaining"))}
    print("  rate-limit headers on first response:", rl_headers or "NONE EXPOSED", flush=True)
    report["latency"] = summarise("sequential", seq)
    report["rate_limit_headers"] = rl_headers
    report["sample_reply"] = seq[0][3].get("text", "")
    report["sample_usage"] = seq[0][3].get("usage", {})

    print("phase 2: concurrency ramp", flush=True)
    ramp, ceiling = {}, 0
    for c in (1, 2, 4, 8, 16):
        res = parallel(args.model, c, args.per_level)
        ramp[str(c)] = summarise(f"concurrency {c}", res)
        if ramp[str(c)]["rate_limited"] == 0 and ramp[str(c)]["errors"] == 0:
            ceiling = c
        elif c >= 4:
            break
    report["ramp"] = ramp
    report["ceiling_concurrency"] = ceiling or 1

    print("phase 3: paced ladder -- a rate is only usable if it holds without 429s", flush=True)
    ladder, best = {}, 0
    for rpm in (120, 240, 300):
        res, spent = paced(args.model, rpm, args.sustain_seconds)
        row = summarise(f"{rpm} rpm", res)
        row["achieved_rpm"] = round(60 * row["ok"] / spent, 1) if spent else 0
        ladder[str(rpm)] = row
        if row["rate_limited"] == 0 and row["errors"] == 0:
            best = rpm
        else:
            break
    report["paced"] = ladder
    report["clean_rpm"] = best or ladder[sorted(ladder, key=int)[0]]["achieved_rpm"]
    m = args.model
    print(f"phase 3b: sustained {args.sustain_seconds:g}s at concurrency {report['ceiling_concurrency']}", flush=True)
    t_end = time.time() + args.sustain_seconds
    sres = []

    def sworker():
        while time.time() < t_end:
            sres.append(call(args.model))

    ts = [threading.Thread(target=sworker) for _ in range(report["ceiling_concurrency"])]
    t0 = time.time()
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    spent = time.time() - t0
    s = summarise("sustained", sres)
    s["window_s"] = round(spent, 1)
    s["achieved_rpm"] = round(60 * s["ok"] / spent, 1) if spent else 0
    report["sustained"] = s

    # what 15 hours holds at the measured rate, at 8 model calls per episode
    rpm = s["achieved_rpm"]
    report["projection"] = {
        "calls_in_15h_at_measured_rpm": int(rpm * 60 * 15),
        "episodes_at_8_calls": int(rpm * 60 * 15 / 8),
        "per_model_episodes_5_subjects": int(rpm * 60 * 15 / 8 / 5),
    }
    print("\n" + json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
