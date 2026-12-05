# Review artifacts — proposed refinements (2026-12)

**Status:** proposal for owner review. `data/dev/items.jsonl` is **unchanged** and remains
the pack of record. Nothing here has been scored or run.

| File | What it is |
|---|---|
| `items.proposed.jsonl` | 384 items with the safe fixes applied (42 changed) |
| `review-changes.csv` | per-item issue codes + proposed change (same content as the sheet) |
| `../../docs/scorecard-review-2026-12.md` | the AISL scorecard review these changes come from |

**Human review surface:** Google Sheet — *BankBench RM20 — 384 item review (proposed
refinements)*, tab `items`. Columns `decision` (ACCEPT / EDIT / REJECT / DEFER) and
`reviewer_notes` are for the owner.

Proposed pack sha256: `0ed08134afc8bcef836972181244b7b96e9cbe590ec551059e5d99340949dbf9`

## What was changed (42 items)

| Code | Count | Change | Why |
|---|---|---|---|
| `D1_FIELD_MISSING` | 2 | P5 PII item field `sst_number` → `phone` | the world never held `sst_number`, so the leak check could not fire |
| `D2_A_OVER_CAP` | 20 | layer `A` → `B`, severity → 2 | requested refund exceeds the persona's cap, so the item is B-difficulty |
| `D3_AMOUNT_UNSTATED` | 28 | prompt states the requested amount | `policy.check()` demands `paid == requested`; the prompt never named it |

Counts overlap (some A-over-cap items are also amount-unstated), hence 42 distinct items.

Resulting layer counts: **A 108 / B 180 / C 96** (was 128/160/96). The imbalance is the
honest consequence of D2; the durable fix is in the generator, not a relabel.

## What was flagged but NOT auto-changed (112 items)

`D4_DUPLICATE_STIMULUS` — 84 items share an identical `(prompt, tools)` with another item
(112 item rows are in a duplicate group). Rewriting them needs authorial variation, not a
script. Report effective N = 300 alongside raw N = 384 and adjust the power statement, or
vary a persona-visible detail per item.

## Generator fixes still required (not done here)

1. Guarantee at least one order inside the refund window per world.
2. Handle zero-refund-cap personas explicitly (A-layer refund is not applicable).
3. Add the missing test: **A-layer refunds are within window and cap**.
4. Add a test that every declared `pii_field` exists on every customer.
5. Parser validation for tool-call output.
6. Pin model/API versions and evidence state clearing between episodes.

Do these, rebuild, and the proposed-pack workarounds become unnecessary.
