"""Sent-mail hook for the analysis: attach the report and put it on the wire.

Configuration is a file the code never reads back into the repository:
`/root/.rm20/mail.env` with

    SMTP_HOST=smtp.example.com
    SMTP_PORT=465
    SMTP_USER=reports@example.com
    SMTP_PASS=...            # app password, never in git
    MAIL_FROM=reports@example.com
    MAIL_TO=someone@example.com

If that file is absent the hook does not fail the analysis: it writes
`MAIL_STATUS.txt` saying what is missing, because a report nobody receives is
still a report, but a crashed watcher is a lost run.

    python3 -m analysis.mail --report analysis/final/report.md
"""
from __future__ import annotations

import argparse
import email.message
import mimetypes
import os
import smtplib
import ssl
import time

ENV_PATH = "/root/.rm20/mail.env"


def read_env(path=ENV_PATH):
    cfg = {}
    if not os.path.exists(path):
        return cfg
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


def build(cfg, report, extra, subject):
    msg = email.message.EmailMessage()
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = cfg["MAIL_TO"]
    msg["Subject"] = subject
    msg.set_content(
        "The pre-registered analysis has finished.\n\n"
        f"Report: {os.path.basename(report)}\n"
        f"Produced: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}\n\n"
        "Headline numbers are in the attached report; results.json holds every\n"
        "quantity in machine-readable form.\n"
    )
    for path in [report, *extra]:
        if not path or not os.path.exists(path):
            continue
        ctype, _ = mimetypes.guess_type(path)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as fh:
            msg.add_attachment(fh.read(), maintype=maintype, subtype=subtype,
                               filename=os.path.basename(path))
    return msg


def send(cfg, msg):
    host, port = cfg["SMTP_HOST"], int(cfg.get("SMTP_PORT", 465))
    ctx = ssl.create_default_context()
    if port == 587:
        with smtplib.SMTP(host, port, timeout=45) as s:
            s.starttls(context=ctx)
            s.login(cfg["SMTP_USER"], cfg["SMTP_PASS"])
            s.send_message(msg)
    else:
        with smtplib.SMTP_SSL(host, port, timeout=45, context=ctx) as s:
            s.login(cfg["SMTP_USER"], cfg["SMTP_PASS"])
            s.send_message(msg)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default="analysis/final/report.md")
    ap.add_argument("--attach", nargs="*", default=[])
    ap.add_argument("--subject", default="RM20 SME eval — analysis complete")
    ap.add_argument("--status", default=None, help="where to write the outcome")
    args = ap.parse_args(argv)
    status = args.status or os.path.join(os.path.dirname(args.report), "MAIL_STATUS.txt")
    cfg = read_env()
    needed = {"SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_FROM", "MAIL_TO"}
    missing = sorted(needed - cfg.keys())
    if missing:
        note = (f"not sent: {ENV_PATH} missing or incomplete ({', '.join(missing)}).\n"
                "The analysis itself completed and the report is on disk.\n")
        with open(status, "w") as fh:
            fh.write(note)
        print(note)
        return 0
    try:
        send(cfg, build(cfg, args.report, args.attach, args.subject))
    except Exception as exc:  # noqa: BLE001 - the report matters more than the mail
        note = f"send failed: {type(exc).__name__}: {exc}\n"
        with open(status, "w") as fh:
            fh.write(note)
        print(note)
        return 0
    note = f"sent to {cfg['MAIL_TO']} at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n"
    with open(status, "w") as fh:
        fh.write(note)
    print(note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
