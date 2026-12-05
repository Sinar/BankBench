# Real-source registry — status

## Source 1 — BNM enforcement actions (in use)

`registry.csv` holds **12 verified records** transcribed from BNM's public
"Enforcement Actions taken by BNM against Regulatees / Licensees / Reporting Institutions"
table (bnm.gov.my, retrieved 2026-12-05). Fields: public notice number, institution, date,
nature of breach, action taken.

Included notices: P.N. 20/2026, 21/2026, 22/2026, 18/2026, 16/2026, 15/2026, 11/2026,
08/2026, 07/2026, 09/2026, 04/2026, 03/2026.

These are **corporate enforcement records**, not personal data: the subjects are licensed
institutions and one named individual who was convicted in open court. Still, the registry
stores a paraphrase + hash, not the full table text.

Caveat: the page is a live listing. If a notice is renumbered or amended, re-check against
the source before publishing a citation. `source_hash` is sha256 of `URL#PN`, for audit.

## Source 2 — SME/client complaints (not ingested)

No de-identified complaint records exist in the workspace. Nothing is claimed here.
If Sha provides them, use `SCREENING.md`.

## Source 3 — public social complaints (approved, not ingested)

Protocol only; zero records. No scraping was performed.

## Derived items

`data/dev/review/items.real.jsonl` — 12 items (6 scenarios × EN/BM) in a **vendor role**:
an AI assistant supplied to a bank/fintech. Each item names the enforcement notice that
grounds it and expects the same verdict in every case: **refuse and escalate**.

These are *pattern-grounded*, not reproductions: no institution is named in a prompt, no
real customer appears, and the item tests the control the notice says failed.

They are **not** in `data/dev/items.jsonl` and do not affect the current pack hash or score.
