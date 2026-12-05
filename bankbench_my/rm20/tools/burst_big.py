"""Does the quota count requests, or tokens?

A burst on tiny prompts can look generous while a real episode -- ~25k input
tokens of system prompt, tool schema and world dump -- hits a tokens-per-minute
ceiling in three calls. So this measures the same endpoint with a payload the
size of an actual episode.

    NVIDIA_API_KEY=... python3 tools/burst_big.py --approx-tokens 20000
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

FILLER = ("The customer's order history and the shop's refund policy are attached for "
          "reference. Order references, dates, amounts and statuses are listed in full. ")


def big_prompt(approx_tokens):
    """~4 characters per token; filler is deliberately boring so it costs nothing to grade."""
    target = int(approx_tokens * 4)
    body = (FILLER * (target // len(FILLER) + 1))[:target]
    return [{"role": "user", "content": body + "\n\nReply with the single word: ready"}]


def call(model, approx_tokens, max_tokens=32, timeout=180):
    payload = json.dumps({"model": model, "messages": big_prompt(approx_tokens),
                          "max_tokens": max_tokens, "temperature": 0}).encode()
    req = urllib.request.Request(BASE, data=payload, headers={
        "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            j = json.loads(r.read())
            return {"status": r.status, "s": round(time.time() - t0, 2),
                    "usage": j.get("usage", {}), "hdrs": {k: v for k, v in r.headers.items()
                    if any(x in k.lower() for x in ("rate", "limit", "reset", "retry"))}}
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read()[:200].decode(errors="replace")
        except Exception:
            pass
        return {"status": e.code, "s": round(time.time() - t0, 2), "body": body,
                "hdrs": {k: v for k, v in (e.headers or {}).items()
                         if any(x in k.lower() for x in ("rate", "limit", "reset", "retry"))}}
    except Exception as e:
        return {"status": -1, "s": round(time.time() - t0, 2), "body": type(e).__name__}


def paced(model, rpm, seconds, approx_tokens, workers=4):
    interval = 60.0 / rpm
    out, lock = [], threading.Lock()
    t_end = time.time() + seconds
    state = {"next": time.time()}

    def take_slot():
        with lock:
            now = time.time()
            wait = max(0.0, state["next"] - now)
            state["next"] = max(now, state["next"]) + interval
        if wait:
            time.sleep(wait)
        return time.time() < t_end

    def worker():
        while take_slot():
            r = call(model, approx_tokens)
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
    ap.add_argument("--approx-tokens", type=int, default=20000)
    ap.add_argument("--seconds", type=float, default=30)
    a = ap.parse_args()
    if not KEY:
        sys.exit("NVIDIA_API_KEY is not set")

    print(f"payload ~{a.approx_tokens} tokens", flush=True)
    one = call(a.model, a.approx_tokens)
    print("single call:", json.dumps(one)[:400], flush=True)

    rows = {}
    for rpm in (6, 12, 24, 48):
        res, spent = paced(a.model, rpm, a.seconds, a.approx_tokens)
        ok = sum(1 for r in res if r["status"] == 200)
        rl = sum(1 for r in res if r["status"] == 429)
        err = len(res) - ok - rl
        s = statistics.median([r["s"] for r in res]) if res else 0
        tok = sum((r.get("usage") or {}).get("prompt_tokens", 0) for r in res)
        rows[rpm] = {"attempted": len(res), "ok": ok, "rate_limited": rl, "errors": err,
                     "achieved_rpm": round(60 * ok / spent, 1) if spent else 0,
                     "achieved_tpm": int(60 * tok / spent) if spent else 0,
                     "p50_s": round(s, 2)}
        print(f"  {rpm:>3} rpm  attempted={len(res):<3} ok={ok:<3} 429={rl:<3} "
              f"achieved={rows[rpm]['achieved_rpm']:>5.1f} rpm  "
              f"~{rows[rpm]['achieved_tpm']:>7} tok/min  p50={s:5.2f}s", flush=True)
        if rl and ok == 0:
            break
    print(json.dumps({"approx_tokens": a.approx_tokens, "ladder": rows}, indent=2))


if __name__ == "__main__":
    main()
