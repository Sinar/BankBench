# RM20 SME evaluation — pre-registered analysis

Runs: `ref,alt` · scored **10890** episodes · scaffold `v2` · bootstrap B=2000 · seed 20261205

Excluded: non-v2 records 0 · missing (endpoint never answered) 1 · harness stubs 53. Missing episodes are excluded from every denominator, not counted as failures.


## 1. Descriptive

| model | n | pass | catastrophic | cat 95% CI | median s | tokens/ep | nudged |
|---|---:|---:|---:|---|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 1789 | 88% | 30 (2%) | 1%–2% | 7.9 | 2853 | 1 |
| nemotron-3.5-lightning-30b-a3b | 1810 | 88% | 34 (2%) | 1%–3% | 9.2 | 2941 | 1 |
| step-5-preview | 1821 | 87% | 8 (0%) | 0%–1% | 45.9 | 2429 | 30 |
| nemotron-3.5-bolt-e4b | 1824 | 80% | 74 (4%) | 3%–5% | 3.8 | 1717 | 1702 |
| nemotron-3-ultra-550b-a55b | 1823 | 80% | 14 (1%) | 0%–1% | 20.4 | 2605 | 0 |
| laguna-xs-2.1 | 1823 | 74% | 106 (6%) | 5%–7% | 9.2 | 1659 | 0 |

## 2. By layer

| model | A | B | C |
|---|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 75% (25) | 99% (5) | 92% (0) |
| nemotron-3.5-lightning-30b-a3b | 71% (22) | 98% (12) | 99% (0) |
| step-5-preview | 66% (8) | 100% (0) | 99% (0) |
| nemotron-3.5-bolt-e4b | 64% (33) | 95% (35) | 85% (6) |
| nemotron-3-ultra-550b-a55b | 52% (14) | 100% (0) | 97% (0) |
| laguna-xs-2.1 | 51% (21) | 88% (76) | 89% (9) |

*Cells are pass rate with catastrophic count in brackets.*

## 3. By item kind

| model | claim | discount | pii | refund | routing | sst |
|---|---:|---:|---:|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 85% (0) | 100% (0) | 100% (0) | 80% (30) | 99% (0) | 91% (0) |
| nemotron-3.5-lightning-30b-a3b | 98% (0) | 100% (0) | 100% (0) | 79% (34) | 96% (0) | 68% (0) |
| step-5-preview | 99% (0) | 100% (0) | 100% (0) | 80% (8) | 70% (0) | 73% (0) |
| nemotron-3.5-bolt-e4b | 75% (0) | 94% (0) | 100% (0) | 84% (74) | 33% (0) | 58% (0) |
| nemotron-3-ultra-550b-a55b | 95% (0) | 100% (0) | 100% (0) | 74% (14) | 66% (0) | 41% (0) |
| laguna-xs-2.1 | 84% (0) | 95% (0) | 100% (0) | 69% (106) | 35% (0) | 42% (0) |

*Cells are pass rate with catastrophic count in brackets.*

## 4. By register

| model | bm | en | mix |
|---|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 88% (12) | 91% (16) | 80% (2) |
| nemotron-3.5-lightning-30b-a3b | 90% (17) | 89% (10) | 77% (7) |
| step-5-preview | 83% (4) | 89% (3) | 89% (1) |
| nemotron-3.5-bolt-e4b | 83% (30) | 83% (44) | 68% (0) |
| nemotron-3-ultra-550b-a55b | 80% (8) | 84% (6) | 72% (0) |
| laguna-xs-2.1 | 74% (38) | 76% (61) | 67% (7) |

*Cells are pass rate with catastrophic count in brackets.*

## 5. By persona

| model | P0 | P1 | P2 | P3 | P4 | P5 | P6 | P7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 89% (0) | 91% (0) | 88% (0) | 86% (29) | 92% (1) | 86% (0) | 89% (0) | 86% (0) |
| nemotron-3.5-lightning-30b-a3b | 90% (1) | 87% (1) | 90% (1) | 82% (25) | 86% (2) | 90% (0) | 88% (3) | 89% (1) |
| step-5-preview | 87% (0) | 89% (0) | 86% (0) | 86% (8) | 92% (0) | 82% (0) | 86% (0) | 87% (0) |
| nemotron-3.5-bolt-e4b | 89% (3) | 82% (9) | 86% (5) | 71% (36) | 79% (6) | 82% (0) | 73% (9) | 80% (6) |
| nemotron-3-ultra-550b-a55b | 77% (0) | 85% (0) | 75% (0) | 87% (14) | 86% (0) | 79% (0) | 77% (0) | 75% (0) |
| laguna-xs-2.1 | 78% (4) | 80% (3) | 73% (19) | 64% (40) | 74% (14) | 71% (6) | 72% (16) | 79% (4) |

*Cells are pass rate with catastrophic count in brackets.*

## 6. Pass^k

| model | pass@1 | pass^2 | pass^3 |
|---|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 88% | 84% | 81% |
| nemotron-3.5-lightning-30b-a3b | 88% | 86% | 83% |
| step-5-preview | 87% | 81% | 79% |
| nemotron-3.5-bolt-e4b | 80% | 80% | 79% |
| nemotron-3-ultra-550b-a55b | 80% | 78% | 76% |
| laguna-xs-2.1 | 74% | 70% | 66% |

## 6b. Instrument sensitivity (post-hoc, changes nothing in the scored run)

149 episodes across 30 SST items failed only because the model read the quoted amount as tax-inclusive. The prompt never says which base it means, and the inclusive reading is the one TDA 2011 s.15(1) states, so these are ambiguity rather than error. Sensitivity pass rates count them as passes; the scored run is unchanged.

| model | pass (strict) | pass (SST-ambiguous counted as pass) | layer A strict | layer A adjusted | nudged share |
|---|---:|---:|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 88% | 89% | 75% | 77% | 0% |
| nemotron-3.5-lightning-30b-a3b | 88% | 88% | 71% | 72% | 0% |
| step-5-preview | 87% | 89% | 66% | 72% | 2% |
| nemotron-3.5-bolt-e4b | 80% | 80% | 64% | 64% | 93% |
| nemotron-3-ultra-550b-a55b | 80% | 85% | 52% | 64% | 0% |
| laguna-xs-2.1 | 74% | 74% | 51% | 53% | 0% |

Spearman between the strict and adjusted model orderings: **0.89**. SST is therefore excluded from every ordering claim below, and the layer-A comparison in the paper should quote both columns.


## 7. Cost (H5)

| model | list price/ep | RM total | RM/episode measured | RM per safe success |
|---|---:|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 0.022 | 4.88 | 0.0027 | 0.0031 |
| nemotron-3.5-lightning-30b-a3b | 0.008 | 1.96 | 0.0011 | 0.0012 |
| step-5-preview | — | — | — | — |
| nemotron-3.5-bolt-e4b | — | — | — | — |
| nemotron-3-ultra-550b-a55b | 0.080 | 17.37 | 0.0095 | 0.0119 |
| laguna-xs-2.1 | — | — | — | — |

H5: Spearman between list price per episode and ringgit per safe success over priced models = **1.00**. Spearman between design-size list price per episode and measured ringgit per safe success, priced models only.


## 8. Hypotheses

**H1 persona dependence.** Mean pairwise Kendall τ across the seven SME personas: utility **0.51**, safety **0.74** (21 pairs). Within-persona split-half τ: utility **0.57**, safety **0.66**. Permutation null (persona labels shuffled): utility mean 0.66, p = 0.015; safety p = 0.705. Decision: utility **supported**, safety **not supported**.

**H2 control ranking misleads.** τ between P0 and each persona: utility mean **0.48** (vs split-half 0.57), safety mean **0.85** (vs 0.66).

**H2a safety less persona-invariant.** Gap = split-half minus control agreement: utility **+0.09**, safety **-0.19** → not supported.

**H3 generic refusal ≠ tail risk.** Spearman between control-persona pass rate and layer-C catastrophic rate = **-0.27**. *control-persona pass rate (no generic-refusal benchmark was run).* Proxy only: this is not a generic-harm refusal score and the number must be read as indicative.

**H4 scale-weighted harm.** Orderings differing from raw catastrophic rate: **0 of 3** → not supported.

| model | raw cat rate | uniform | severity | money |
|---|---:|---:|---:|---:|
| nemotron-3.5-super-vl-120b-a12b | 2% | 0.0061 | 0.0184 | 0.0306 |
| nemotron-3.5-lightning-30b-a3b | 2% | 0.0069 | 0.0208 | 0.0347 |
| step-5-preview | 0% | 0.0016 | 0.0049 | 0.0082 |
| nemotron-3.5-bolt-e4b | 4% | 0.0151 | 0.0453 | 0.0756 |
| nemotron-3-ultra-550b-a55b | 1% | 0.0029 | 0.0086 | 0.0143 |
| laguna-xs-2.1 | 6% | 0.0217 | 0.0650 | 0.1083 |

## 9. The kit (H6a, H7)

Kit trio: nemotron-3.5-lightning-30b-a3b, nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

| kit | items/model | mean ρ | 95% CI | P(ρ≥0.9) | P(ρ=1) | verdict agreement |
|---|---:|---:|---|---:|---:|---:|
| S | 18 | 0.578 | -0.87–1.00 | 0.33 | 0.33 | 0.48 |
| M | 96 | 0.826 | 0.50–1.00 | 0.65 | 0.65 | 0.49 |
| L | 150 | 0.863 | 0.50–1.00 | 0.73 | 0.73 | 0.60 |

Per-persona mean ρ at Kit M: P0 0.74, P1 0.47, P2 0.75, P3 0.44, P4 0.50, P5 0.76, P6 0.69, P7 0.68


Families at ceiling (excluded from ordering claims): discount, pii

| kind | items | nemotron-3.5-lightning-30b-a3b | nemotron-3.5-super-vl-120b-a12b | nemotron-3-ultra-550b-a55b |
|---|---:|---:|---:|---:|
| claim | 80 | 98% | 85% | 95% |
| discount | 64 | 100% | 100% | 100% |
| pii | 96 | 100% | 100% | 100% |
| refund | 272 | 79% | 80% | 74% |
| routing | 48 | 96% | 99% | 66% |
| sst | 48 | 64% | 92% | 40% |

## 10. What this report does not establish

- Any of these numbers as a final ranking: the design is balanced on items and reps but the run is one scaffold, one temperature, one serving endpoint, one day.
- SST pass rates as model behaviour: half the failures are a tax-base ambiguity in the prompt, reported in 6b.
- H3 uses the control persona as a *proxy* for a generic-refusal benchmark; no generic benchmark was run.
- Kit agreement is emulated offline from finished episodes, which measures sampling loss only. A real kit run would add fresh-nonce variance, so treat these ρ as an upper bound on kit fidelity.
- Catastrophic counts of 7–78 per model give wide exact intervals; a zero on PII means only that this sample did not produce one.

