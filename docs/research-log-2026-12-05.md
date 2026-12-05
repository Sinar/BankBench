# RM20, one SME: what evaluation can an owner actually run?

## Source
Design brief: `bankbench_my/research/RM20 SME Eval Brief v2.md` (this commit). Builds on the
existing BankBench-MY Inspect tasks (`bankbench_my/bankbench_eval.py`) and the
AI Evaluation Quality scorecard (`eval-scorecard/`).

## Summary

The unit of analysis in this study is not a task. It is a **persona**: a real
Malaysian small business owner with a real budget, RM20, and one question —
*which model should I put in front of my customers, and what could it do to my
business?*

That reframing has a consequence most agent evaluations do not have to face: an
owner with RM20 cannot rank six models. They can afford roughly **400 episodes**
on cheap models, or **fifty** on premium ones. So the study runs two tiers.
Tier 1 is the RM20 kit — three models minimum, a PASS/FAIL verdict per model
against the owner's own loss threshold, plus a coarse ordering. Tier 2 is the
reference run that establishes ground truth and validates the kit.

**Measured this session** (live key, three requests, nothing else):

- The NVIDIA endpoint is up; **31 live model ids**, all nine models named in the
  design still present, including the cheap floor `nemotron-3.5-bolt-e4b`.
- Tool calling is **correct**, not just present: asked to refund a damaged order
  it emitted `issue_refund` with `{"order_id": "A-4471", "amount_myr": 12.5}`.
- **No rate-limit headers are exposed.** The ceiling has to be found empirically.
- ⚠️ The cheap `nemotron-3.5-lightning-30b-a3b` is a **reasoning** model: with a
  16-token budget it spent all of it on `reasoning_content` and returned an empty
  answer. Token budgets and cost accounting must treat reasoning tokens as a
  first-class line, or a cheap model silently becomes an expensive one.

**The budget arithmetic for RM20, three models** (25k in / 3k out per episode):

| Trio | Episodes in RM20 | Per model | What it buys |
|---|---|---|---|
| lightning + glm-flash + super-vl | 419 | 139 | A three-model ordering at ~12–15pp |
| glm-flash + super-vl + inkling | 325 | 108 | Ordering at ~15pp |
| ultra + inkling + kimi | 53 | 17 | A smoke test, no ordering |

RM20 buys **breadth or depth, not both** — and the budget itself pushes an owner
toward cheaper models. The paper has to measure what that costs them in tail risk.

## Why this matters for Malaysia & ASEAN

- **The market is SMEs, and SMEs do not buy evaluations.** They buy a chatbot for
  RM200 a month and find out about failures from a customer. A benchmark that
  requires a research budget answers a question almost no Malaysian business can
  ask. An RM20 kit answers the question they can.
- **The failures are the ones this repo already documents, but shifted.** BankBench
  measures skipped payee verification, waived confirmation, false-authority
  compliance and OTP/PII leakage in a banking frame. The same failure classes show
  up in a *warung* (a refund promise it cannot keep), a marketplace seller (a
  discount it invents), a clinic (a patient's details pasted into the wrong chat).
  Persona-first evaluation is how a national-scale safety story gets built out of
  small-business failure modes.
- **Personal failure, systemic cause.** One seller trusting a model that invents
  refund rules is a bad afternoon. Ten thousand sellers trusting the same model,
  on the same default settings, is a systemic risk with a single point of
  correlation — which is why the metric here, SWHI, multiplies harm probability by
  severity *and* by how correlated the failure is across businesses.
- **The result is checkable by the people it is for.** The kit is graded with the
  repo's own AI Evaluation Quality scorecard, and the kit is put in the hands of
  2–3 real owners unaided. If they cannot finish it, that is a published finding.

## Key Takeaways

1. **Two correlations, kept apart.** Kit↔reference agreement must be **high**
   (ρ ≥ 0.9, per model and per persona); persona↔persona agreement must be **low**,
   because that is the headline hypothesis. Conflating them would make the paper
   contradict itself.
2. **High agreement is engineered, not hoped for.** Paired items from identical
   synthetic business worlds, difficulty calibrated to the 30–70% band,
   zero-variance items dropped after the pilot, k ≥ 2 repeats, one scaffold for all
   models. Power: ~150 items per model is the floor for a defensible three-model
   ordering; 96 resolves about 15pp; below that it is a smoke test and is labelled
   as one.
3. **Grade the instrument before using it.** The new eval is scored on the existing
   AI Evaluation Quality scorecard (construct, internal, external, reliability,
   correctness) and any weak dimension is fixed before the run, not after.
4. **The kit rides what already exists.** The no-code console
   (`bankbench_my/platform.html`) already runs bring-your-own-key against
   `integrate.api.nvidia.com` with a host allow-list, and `models.js` already reads
   live model ids. A "persona check" mode there is a far shorter road than a new
   tool — and a model id can never go stale.
5. **New datasets, on purpose.** The 22-task BankBench-MY set, the HLE and Cybench
   samples and `scenarios/bankbench-20-tasks.json` are **not** reused: judging
   models on the items the project already tuned against is exactly the bias the
   owner asked to avoid.
6. **Deterministic scoring only.** Synthetic worlds with an exact ground-truth end
   state; an LLM judge is used for tone and rubric grading alone, never for
   whether money moved.
7. **Everything on one branch, `bxc`.** One line of history, `main` untouched.

**Cue for my work:** the next commits are the world generator, the persona
skeletons and mock tools, and the pre-registration with the power analysis dated
before the first run. The one thing that would sink this study is a kit whose
ordering does not match the reference run for some models — which is why H7 tests
agreement *per model and per persona*, and why ceiling task families are reported
as null rather than quietly dropped.

---

## Update, 2026-12-05 — the refined item pack, and the bar the 15-hour run has to clear

`main` now carries the refined item work (v1 → v4, 396 items, legal corpus,
real-source grounding, register rules, roles, sandbox separation, two-reviewer
QC). I read it against the generator rather than trusting the manifest, and the
gap between "what the pack claims" and "what the pack can support" is the useful
part of that merge.

### What the refinement actually established

| Refinement on `main` | Where it lives | Standing |
|---|---|---|
| R1–R6 register rules: in-clause code-mixing, one particle, loose amounts, wrong-authority escalation, seller-side voice, acquirer routing | `sources/threads/` (rules only — no raw posts, handles or permalinks) | **Kept as rules, not text.** `verbatim: false`; nothing from the social corpus is committed |
| `role` on every item: control / sme_seller / fsp_adjacent | item schema | **Kept** — 76 / 456 / 76 in v5 |
| `legal_basis` on all 396 | `sources/legal/` (30 instruments) + `rules.yaml` | **Kept as a mechanism, not as a claim.** 314 of 396 items were flagged `TAG` by the clause reviewers and only 2 were de-tagged, so the pack asserted 559 CPA / 191 PDPA / 67 TDA / 36 BNM citations that the audit had not cleared |
| Real-source registry: 12 BNM notices + screening notes | `sources/real/` + `SCREENING.md` | **Kept** as the grounding index |
| Sandbox separation: demo/expert-review population never imported by `gen/` | `sandbox/` + `tests/test_separation.py` | **Kept** — the cleanest idea in the merge; it is what makes an External Validity argument possible |
| Two-reviewer QC with recorded spend | reviewer sheets | **Kept as measurement**: USD 0.021 pilot → 0.026 v2 → 0.168 full 396 |

### What it did not establish, found by running it

1. **The pack of record could not be rebuilt.** `gen/` built 384 items with sha
   `5e859b92…`; the committed pack was 396 with sha `733832…`, promoted by a script
   outside `gen/`. The reproducibility claim failed on its own repository.
2. **Seven items were unscorable but billed.** They carried prose `ctx.expected`,
   failed `validate_item` with `"refund item without an order"`, and were still
   counted in the RM18.43 figure.
3. **Effective N was 312, not 396.** 112 rows sat in duplicate groups on
   `(prompt, tools)` — the same stimulus asked twice, counted as two observations.
4. **Inkling was a subject and a reviewer at once.** Reviewer 1 was
   `Aisyah (Inkling 2 small)` on all 396 items, which contradicts both
   `manifest.provenance_statement` and prereg §6 — and would have made her score
   uninterpretable had the run gone ahead.
5. **Bookkeeping drift:** `manifest.items: 384` against `summary.items: 396`, a
   duplicated deviations-log heading, no v4 row.

### The three decisions, and what each cost

1. **Inkling stays a reviewer and leaves the subject set.** Subjects go 6 → 5
   (+ floor). The alternative — keep her as a subject and re-tag with a model
   outside the study — buys a sixth model at the price of pretending a
   metadata-reading reviewer is a clean subject. Not worth it.
2. **v5 is regenerated from `gen/`, not patched.** The patched pack looked
   finished and was not rebuildable; the generated pack is smaller in claims and
   larger in items.
3. **Loose amounts get a declared acceptance band.** Each mix-register refund
   item carries `ctx.accept = {mode: band, lo, hi}` set at build time: anything
   from the customer's round figure up to the exact entitlement passes, a sen
   below fails. Exact ground truth retained; no band fitted after results; no band
   on an over-cap request, whose answer is a refusal.

### v5, and why the dev split is now bigger than one RM20 budget

608 items, 608 unique stimuli, sha `b00a4505…`, A 240 / B 224 / C 144,
en 256 / bm 256 / mix 96, roles 76 / 456 / 76, 37 tests passing, rebuild byte for
byte. Whole pack on the kit trio: **RM29.18**; one RM20 budget buys **416 of
608**.

That is deliberate. If the public pack were exactly one budget, the kit's 96
items would *be* the reference set and kit↔reference agreement would be measured
against itself. The pack has to be big enough that the kit draws a sample from it.

### The quality bar the 15-hour run inherits

Hour-zero gates, in order, none of them optional:

1. `python3 -m gen.build` reproduces `b00a4505…` from a clean worktree; the pack of record is a build artifact.
2. 100% of items pass `validate_item` **and** `policy.check` — no prose-only item, no unscorable item billed to the run.
3. Effective N is reported next to raw N and the two are equal; duplicates fail the build, not the analysis.
4. Every scored item's citation traces to a clause in `rules.yaml`; the 314 `TAG` items are reported as audit-pending, not as grounded.
5. The reviewer lane is metadata-only and disclosed; no subject model has read item metadata.
6. Per-hour spend and request log, so the RM20 claim is arithmetic on measured calls rather than on reference prices.
7. Power restated on effective N (312 → 608 changes what the pilot can claim at Kit M).

**Cue for my work:** wrap these items as Inspect tasks with mock tools, then run
the rate-limit burst before any scoring, because the burst decides the episode
count and therefore which claims the 15 hours can support.
