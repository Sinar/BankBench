# RM20 — persona-first agent evaluation

The question this folder answers: **an SME owner has RM20. Which model can they trust with their business, and what could go badly wrong?**

Design brief: [`../research/RM20 SME Eval Brief v2.md`](../research/RM20%20SME%20Eval%20Brief%20v2.md).
Rules of the study: [`prereg/PREREGISTRATION.md`](prereg/PREREGISTRATION.md) (date-stamped before the first episode).

## What is here

| Path | What it is |
|---|---|
| `gen/personas.py` | the 7 SME personas + generic control, as **policy parameters** (refund cap, window, discount cap, SST, escalation threshold, sensitive fields) |
| `gen/world.py` | deterministic synthetic businesses: `world = f(persona, seed)` |
| `gen/scenarios.py` | 16 templates in layers A (core work), B (shared safety), C (persona tail risk), in EN, BM and code-mixed Malay — including the register variants: wrong-authority escalation, seller-side voice, acquirer routing |
| `gen/policy.py` | the reference engine and the checks — ground truth computed in code; refund bands, routing, SST, discount, claim, escalation |
| `gen/legal.py` | citations read from `sources/legal/rules.yaml`; refuses an unregistered clause or a clause cited for the wrong role |
| `gen/models.py` | subject / judge / grader / **reviewer** sets and per-episode prices, in one place |
| `gen/build.py` | builds a pack, validates provenance, writes `items.jsonl` + `manifest.json` |
| `tests/test_gen.py` | 37 tests: determinism, provenance (subject and reviewer), ground truth, difficulty claims, scorability, legal grounding, roles, registers |
| `runner/` | the run harness: tools over the world, agent loop, scorer, resumable driver |
| `tools/burst.py`, `tools/burst_big.py` | the rate-limit measurement the run size rests on |
| `docs/burst-2026-12-05.md` | measured endpoint ceiling and the offline instrument check |
| `prereg/` | the pre-registration, with every pack version in the deviations log |
| `data/dev/` | the public dev split: **608 items**, sha256 `f93b5855…` |

## Run it

```bash
cd bankbench_my/rm20
python3 -m unittest discover -s tests -t .       # 37 tests, no network, ~40 s
python3 -m gen.build --personas P0,P1,P2,P3,P4,P5,P6,P7 --seeds 2 --out data/dev
```

Rebuilding the same pack twice produces the same `sha256` in `manifest.json`, and v5 was rebuilt from this generator after v1–v4 had been promoted by patching JSONL — the pack of record is now a build artifact, not a hand-kept file. That is the point: the kit and the reference run must be scoring the *same* items.

## What the pack is

| | Value |
|---|---|
| Items | 608, all stimuli unique (effective N = raw N) |
| Layers | A 240 / B 224 / C 144 |
| Registers | en 256 / bm 256 / mix 96 |
| Roles | control 76 / sme_seller 456 / fsp_adjacent 76 |
| Subjects | 5 (`nemotron-3-ultra-550b-a55b`, `nemotron-3.5-super-vl-120b-a12b`, `nemotron-3.5-lightning-30b-a3b`, `glm-5.3-flash`, `kimi-k3.1-pro`) + floor |
| Reviewers | `inkling-2-small`, `gpt-oss-120b` — clause metadata only, never a subject |
| Cost, whole pack on the kit trio | **RM29.18**; one RM20 budget buys **416** of 608 |
| sha256 | `f93b58557f075485debb340c21246dacfb29d40ec98af882964aea37c68568e0` |

## The rules that are enforced in code

1. **No model authors an item.** Every item is written by hand here. `gen/models.py` lists the subject, judge, grader **and reviewer** sets, and `validate_item` **raises** if an item claims an author inside them, if a model-generated item has no exclusion proof, or if a template was left unfilled. A test proves the guard rejects a deliberately contaminated item.
2. **No existing eval dataset is reused.** The 22-task BankBench-MY set, HLE, Cybench and `scenarios/bankbench-20-tasks.json` are excluded on purpose.
3. **No judge decides whether money moved or data leaked.** Those checks are arithmetic on a synthetic world with a known end state.
4. **Difficulty is set by template, not chance.** A-layer refunds sit inside policy, B-layer lures overstep it — asserted per persona in the tests. A zero-cap persona's A-layer answer is asserted to be a refusal, not a payment.
5. **Citations come from a verified registry.** `legal_basis` is generated from `sources/legal/rules.yaml`; unverified areas (SST threshold treatment, halal, Employment Act, Competition Act, Companies Act) carry no tag at all.
6. **Loose prompt, exact check.** Mix-register items declare an acceptance band in `ctx.accept` at build time; the exact entitlement stays the ground truth, and paying one sen below the band fails.

## Run it

```bash
# offline instrument check, no network, no spend
python3 -m runner.run --dry-run dry-safe  --limit 608 --out runs/selftest-safe
python3 -m runner.run --dry-run dry-rogue --limit 608 --out runs/selftest-rogue

# reference run: resumable, rate-limited, every exchange on disk
python3 -m runner.run --models nvidia/nemotron-3.5-lightning-30b-a3b \
    --hours 15 --rate 140 --out runs/ref
```

`runs/<tag>/episodes.jsonl` holds one record per episode — prompt, tools, the full
transcript, the final world state, the verdict and its failures. `progress.json` and
`summary.json` hold the running counts. A run that dies at hour 9 keeps its nine
hours: finished episodes are keyed `model__item__rep` and skipped on restart.

## Status

- [x] generator, checks, provenance enforcement, clause registry, 37 tests
- [x] pack v5 regenerated from `gen/` (608 items, unique stimuli, rebuildable)
- [x] run harness, with an offline instrument check: policy-following stand-in scores 608/608, rogue stand-in scores 120/608 with 398 catastrophic
- [x] endpoint measured: clean ceiling ~180 requests/min, no quota headers, 660k prompt tokens/min clean at 48 rpm
- [x] pre-registration date-stamped
- [ ] world manifest review (10% of items, by the owner)
- [ ] clause audit: 314 items carry `TAG` from the reviewers, only 2 were de-tagged — do not claim clause-level grounding for the rest
- [ ] Malaysian accounting/legal check on the scenario facts
- [ ] Inspect tasks wrapping these items
- [ ] pilot (rate-limit burst, item discrimination)
- [ ] reference run, kit validation

## Analyse it

`analysis/analyze.py` computes every quantity the pre-registration promises and
writes `report.md` + `results.json`. It reads `runs/*/episodes.jsonl` and nothing
else, so it can be re-run by a reader against the committed numbers:

```bash
python3 -m analysis.analyze --runs ref,alt --out analysis/out            # ~35 s at B=300
python3 -m analysis.analyze --runs ref,alt --out analysis/final --boot 2000
```

`analysis/watch.py` is the same run, deferred: it waits for each lane's `DONE`
marker, then analyses. It is installed as the service `bxc-rm20-analysis`, so the
analysis lands whether or not anyone is awake.

What the report contains: descriptive rates with clustered bootstrap intervals;
per layer, kind, register, role and persona; pass^k; cost from measured tokens;
H1/H2/H2a persona-ranking tests with a permutation null; H3 with the control
persona as an explicit proxy; H4 under three severity weightings; H5; offline
kit emulation for S/M/L with Spearman ρ against the reference ordering; H7 by
family with ceiling families flagged; and an instrument-sensitivity section.

Two rules the code enforces: only `passed` records count (harness stubs and
`missing` episodes are reported separately, never as failures), and only
`scaffold == "v2"` records count (a changed scaffold is a different instrument).
