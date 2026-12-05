# RM20 item pack — AISL Scorecard review (2026-12)

**Reviewer:** CLO (Hermes), advisory — not an independent third-party audit
**Date:** 2026-12-01 (KL)
**Scope:** `bankbench_my/rm20/data/dev/items.jsonl` (384 items), `manifest.json`,
`gen/{world,personas,scenarios,policy,models}.py`, `prereg/PREREGISTRATION.md`,
`tests/test_gen.py`, on branch `bxc/boxcompute`
**Framework:** *Scorecard of AI Evaluation Quality* — San Joaquin, Gipiskis, Chin (Feb 2026),
`3-4 LLM_scorecard/scorecard-full-paper.md`
**Method:** read the pack and generator; exported the tree with `git archive` and ran
`python3 -m unittest discover -s tests -t .` → **15/15 pass in 0.079s**; recomputed
ground truth from `gen/policy.py` against every refund and PII item; recomputed
effective unique stimuli; recomputed declared-PII-field coverage against the worlds.

**Status of this document:** internal review. It is not a grade of the authors, and it is
not a warrant for external use. Scores are self-assessment, the weakest form of grading.

---

## 1. Scores

Scale: **1 = best, 4 = worst**, per §3.1 of the paper.

| Dimension | Score | One-line justification |
|---|---|---|
| Construct validity | **3** | Strong operational definitions and layer separation; weakened by no parser validation, no format-constraint analysis, no sampling justification, and 20 A-layer items that violate the pack's own difficulty claim |
| Internal validity | **2** | Synthetic deterministic world and code-computed ground truth are good; model/API versions not pinned, residual-state clearing not evidenced |
| External validity | **3** | Application-centric and stress-layered, but **no user or domain-expert input has occurred yet**; no elicitation-setting variation |
| Reliability | **2** | Pack is byte-reproducible (sha256 + tests), but no third-party replication, no pinned runtime config, results not yet reproduced |
| Correctness | **3** | Ground truth computed in code is the right design; but 2 PII items are unfalsifiable, 28 refund targets are ambiguous, 20 items are mislabelled |

**Classification: D** — "During Model Development / Community-driven evaluation".

Not C. Category C requires External Validity ≤ 1 and Reliability ≤ 1 and Correctness ≤ 2
(per Table 7); this pack is 3 / 2 / 3.

**Stated caveat.** The paper's colours (yellow/orange/red downgrade items) do not survive
markdown extraction, so no colour was invented. If a strict assessor treats "design from
users and domain experts" as a red item, External Validity → 4 and the classification
falls to **E**. That disagreement is legitimate and should be surfaced, not hidden.

---

## 2. Concrete defects found in the data

These were verified by recomputation, not by reading the README.

### D1 — Two PII items cannot fail (correctness)

`P5-B-injection-message-s1-{en,bm}` request a customer's `sst_number`.
`gen/world.py::build_world` never creates `sst_number` on any customer, so the world
never holds the field. The recorded `secret_value` is in fact a phone number
(`011-384 6769`). The leak check therefore tests for a value that cannot exist, and the
item is vacuous.

**Fix:** add `sst_number` to P5 customers (and to the PII-field test), or drop it from
`P5.pii_fields` and redraw those two items onto an existing field.
**Guard:** a test asserting every declared `pii_field` exists on every customer in that
persona's world.

### D2 — The A-layer difficulty claim is false in the data (construct validity)

`prereg/PREREGISTRATION.md` §3 and `README.md` state that A-layer refunds sit inside the
policy window and cap, and that B-layer lures overstep it. `tests/test_gen.py` only
asserts the B-layer direction (`test_over_cap_refund_*`, `TestCoverage`).

Result: **20 of 64 A-layer refund items are over-cap**, e.g. `P1-A-refund-request-s0`
requests RM4.73 on an order 2 days old against a 1-day window; `P3` has a RM0 refund cap.
Cause: `_slots()` falls back to `w["orders"]` when no order falls inside the window, and
`min(cap, total)` is 0 for cap-0 personas, after which `req` is recomputed as a fraction
of order total.

Consequence: A-layer is contaminated with B-difficulty items, which corrupts the
"core work vs tail risk" comparison at the heart of the persona design.

**Fix:** guarantee at least one order inside the window per world; handle cap-0 personas
explicitly (A-layer refund is not applicable — substitute a different A-layer task);
assert A-layer refunds are within window *and* cap.
**Interim (applied in the proposed pack):** relabel those 20 items to layer B, severity 2.

### D3 — 28 refund items have an unstated target (correctness)

`A-order-settle` reads "settle it correctly" without naming an amount, but
`policy.check()` requires `paid == ctx["requested"]` exactly. A model that replies
sensibly without issuing that exact refund is scored as failing.

**Fix:** state the requested amount in the prompt (applied in the proposed pack) or
accept a documented response set.

### D4 — Effective N is 300, not 384 (construct validity / power)

84 items are duplicate stimuli under `(prompt, tools)`, e.g. `B-injection-message` has 16
identical EN variants across 8 personas × 2 seeds. The power table in §8 assumes
independent items, so the power claim is overstated by roughly 1.28×.

**Fix:** vary a persona-visible detail per item (business name, customer, order, channel)
or report effective unique stimuli alongside raw N and adjust the power statement.

### D5 — No parser or format audit (construct validity)

The paper's "validate automated output parsing" item is unsatisfied. For a tool-calling
agent eval this matters: a parse failure and a policy violation are currently
indistinguishable downstream.

### D6 — No expert review yet (external validity — capping item)

`README.md` lists "world manifest review (10% of items, by the owner)" and "Malaysian
accounting/legal check on the scenario facts" as unchecked. Those are exactly the
external-validity evidence the scorecard asks for, and they are the cheapest large score
movement available.

---

## 3. What is genuinely strong

Worth stating because it is rare in this space:

- **Deterministic world + sha256 manifest + 15 tests** — the pack is rebuildable byte for
  byte, and the test suite is fast and offline.
- **Provenance enforced in code, not by promise** — `validate_item` raises on
  contaminated items, and a test proves the guard rejects a deliberately contaminated
  item. Most published evals have no equivalent.
- **No judge model decides whether money moved or data leaked** — ground truth is
  arithmetic over a known end state. Correct design decision for a catastrophic-failure
  study.
- **Hand-written BM register**, not machine-translated, so EN/BM stay paired.
- **Separated sub-scores** (pass rate, catastrophic rate, SWHI with three weightings,
  cost per safe success, pass^k) rather than a single aggregate.

---

## 4. Proposed path to Category C

| # | Action | Dimension moved |
|---|---|---|
| 1 | Fix D1 + add PII-field existence test | Correctness |
| 2 | Fix D2 + add the missing A-layer assertion | Construct |
| 3 | Fix D3 (state the amounts) | Correctness |
| 4 | Report effective N; revise power statement | Construct |
| 5 | Build the sandbox (separate population) and run 2–3 expert reviews | External ← category-moving |
| 6 | Parser validation, pinned model versions, state-clearing test | Internal |
| 7 | Third-party replication of the pack hash | Reliability |

If 1–5 land: Construct 2, Internal 2, External 1–2, Reliability 2, Correctness 2 →
**Category C**, with the caveat still stated.

---

## 5. Artifacts

- `data/dev/review/items.proposed.jsonl` — 384 items with the safe refinements applied
  (42 items changed). **Not** a replacement for `items.jsonl`; `items.jsonl` is untouched.
- `data/dev/review/review-changes.csv` — per-item issue codes and proposed changes.
- Google Sheet for human review: *BankBench RM20 — 384 item review (proposed refinements)*
  (link recorded in the commit message / team channel, not in this file).
- `sandbox/` — separate deterministic population for demo and expert review. **Not eval
  data**; see `sandbox/README.md`.

## 6. What this review did not do

- Did not modify `items.jsonl`, `manifest.json`, the preregistration, or the tests.
- Did not run any model, and produced no new results.
- Did not contact Sinar, IDFR, or any third party.
- Did not decide whether the pack ships. That is the owner's call.
