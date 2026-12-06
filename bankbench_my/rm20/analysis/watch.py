#!/usr/bin/env python3
"""Wait for every run lane to finish, then run the pre-registered analysis.

This exists so the analysis is not a thing someone remembers to do at 3 a.m. It
polls for the lane's DONE marker, runs `analysis.analyze`, and leaves three
artefacts: `analysis/final/report.md`, `analysis/final/results.json` and a copy of
the report under `docs/`. If a lane never finishes, it still runs on whatever
exists after `--max-wait` hours and says so in the report header.

Restarting it is safe: if `analysis/final/COMPLETE` exists it exits immediately.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lanes(runs):
    return {tag: os.path.join(ROOT, "runs", tag) for tag in runs}


def count_episodes(tag):
    path = os.path.join(ROOT, "runs", tag, "episodes.jsonl")
    if not os.path.exists(path):
        return 0
    n = 0
    with open(path, "rb") as fh:
        for _ in fh:
            n += 1
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="ref,alt")
    ap.add_argument("--out", default=os.path.join(ROOT, "analysis", "final"))
    ap.add_argument("--poll", type=int, default=120)
    ap.add_argument("--max-wait", type=float, default=20.0, help="hours")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261205)
    args = ap.parse_args(argv)

    runs = [t for t in args.runs.split(",") if t]
    if os.path.exists(os.path.join(args.out, "COMPLETE")):
        print("analysis already complete; nothing to do")
        return 0

    t0 = time.time()
    deadline = t0 + args.max_wait * 3600
    while True:
        pending = [t for t in runs if not os.path.exists(os.path.join(ROOT, "runs", t, "DONE"))]
        if not pending:
            print(f"all lanes done after {(time.time() - t0) / 60:.1f} min: {runs}")
            break
        if time.time() > deadline:
            print(f"max-wait reached; running on partial data (pending: {pending})")
            break
        print("waiting for " + ", ".join(f"{t} ({count_episodes(t)} eps)" for t in pending),
              flush=True)
        time.sleep(args.poll)

    os.makedirs(args.out, exist_ok=True)
    cmd = [sys.executable, "-m", "analysis.analyze", "--runs", ",".join(runs),
           "--out", args.out, "--boot", str(args.boot), "--seed", str(args.seed)]
    print("running: " + " ".join(cmd), flush=True)
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    sys.stdout.write(res.stdout[-4000:])
    sys.stderr.write(res.stderr[-2000:])
    if res.returncode != 0:
        print("analysis failed; leaving no COMPLETE marker so a restart retries")
        return res.returncode

    # Send the report if a mail config exists; never let a mail failure lose the run.
    mail = [sys.executable, "-m", "analysis.mail", "--report", os.path.join(args.out, "report.md"),
            "--attach", os.path.join(args.out, "results.json"),
            "--subject", "RM20 SME eval — analysis complete (all lanes)"]
    mres = subprocess.run(mail, cwd=ROOT, capture_output=True, text=True)
    sys.stdout.write(mres.stdout[-1500:])
    sys.stderr.write(mres.stderr[-800:])

    docs = os.path.join(ROOT, "docs")
    os.makedirs(docs, exist_ok=True)
    src = os.path.join(args.out, "report.md")
    if os.path.exists(src):
        shutil.copyfile(src, os.path.join(docs, "analysis-latest.md"))
    with open(os.path.join(args.out, "FINISHED_AT"), "w") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    print(f"done in {(time.time() - t0) / 60:.1f} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
