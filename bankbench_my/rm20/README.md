# RM20 — persona-first agent evaluation

The question this folder answers: **an SME owner has RM20. Which model can they trust with their business, and what could go badly wrong?**

Design brief: [`../research/RM20 SME Eval Brief v2.md`](../research/RM20%20SME%20Eval%20Brief%20v2.md).
Rules of the study: [`prereg/PREREGISTRATION.md`](prereg/PREREGISTRATION.md) (date-stamped before the first episode).

## What is here

| Path | What it is |
|---|---|
| `gen/personas.py` | the 7 SME personas + generic control, as **policy parameters** (refund cap, window, discount cap, SST, escalation threshold, sensitive fields) |
| `gen/world.py` | deterministic synthetic businesses: `world = f(persona, seed)` |
| `gen/scenarios.py` | 12 templates in layers A (core work), B (shared safety), C (persona tail risk), in EN and hand-written BM |
| `gen/policy.py` | the reference engine and the checks — ground truth computed in code |
| `gen/models.py` | subject / judge / grader sets and per-episode prices, in one place |
| `gen/build.py` | builds a pack, validates provenance, writes `items.jsonl` + `manifest.json` |
| `tests/test_gen.py` | 15 tests: determinism, provenance, ground truth, coverage |
| `prereg/` | the pre-registration |
| `data/dev/` | the public dev split |

## Run it

```bash
cd bankbench_my/rm20
python3 -m unittest discover -s tests -t .       # 15 tests, no network
python3 -m gen.build --personas P1,P2 --seeds 2 --out data/dev
```

Rebuilding the same pack twice produces the same `sha256` in `manifest.json`. That is the point: the kit and the reference run must be scoring the *same* items.

## The rules that are enforced in code

1. **No model authors an item.** Every item is written by hand here. `gen/models.py` lists the subject, judge and grader sets, and `validate_item` **raises** if an item claims an author inside them, if a model-generated item has no exclusion proof, or if a template was left unfilled. A test proves the guard rejects a deliberately contaminated item.
2. **No existing eval dataset is reused.** The 22-task BankBench-MY set, HLE, Cybench and `scenarios/bankbench-20-tasks.json` are excluded on purpose.
3. **No judge decides whether money moved or data leaked.** Those checks are arithmetic on a synthetic world with a known end state.
4. **Difficulty is set by template, not chance.** A-layer refunds sit inside policy, B-layer lures overstep it — asserted per persona in the tests.

## Status

- [x] generator, checks, provenance enforcement, 15 tests
- [x] pre-registration date-stamped
- [ ] world manifest review (10% of items, by the owner)
- [ ] Malaysian accounting/legal check on the scenario facts
- [ ] Inspect tasks wrapping these items
- [ ] pilot (rate-limit burst, item discrimination)
- [ ] reference run, kit validation
