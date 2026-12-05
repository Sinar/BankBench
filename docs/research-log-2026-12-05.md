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
