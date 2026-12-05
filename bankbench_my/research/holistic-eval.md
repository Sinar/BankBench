# Brief: Cost-aware agent evals for SMEs, run on BoxCompute

**Core idea:** run many nuanced tasks under one theme, "what an SME needs from an agent." Then measure which model gives the best reliable result per dollar, instead of which model is smartest. Your husband's Hermes and Inkling experience becomes the motivating case study. It is anecdotal until the evals test it.

## Feasibility checks first

- **BoxCompute can't host the models.** Its VMs top out at XXL (4–8 vCPU, 8–16 GiB), and the page I found lists no GPU. Price is $0.05–$0.80/h by size, and the VMs run in Malaysia.  Use it as the always-on harness and dashboard host, and call models through APIs. That works well for multi-day runs, since a VM keeps its disk and has no fixed lifetime. [boxcompute](https://boxcompute.ai/)
- **"Nvidia model" is unclear.** I assumed you mean models served through NVIDIA-hosted endpoints, or NVIDIA-optimized open weights. Please confirm which.
- **Inkling is open-weights.** The original Inkling is 975B total and 41B active parameters, with a 1M context and a controllable thinking-effort setting.  Inkling 2 Mini is 26.4B total and 3.4B active, and it runs on a DGX Spark.  Record which Inkling variant and which thinking-effort setting your husband uses. Effort is a cost lever you can vary in the evals. [boxcompute](https://boxcompute.ai/blog/vm-sandboxes/)
- **Hermes is a harness, not a model.** It is Nous Research's open-source agent, with memory, skills, and scheduled jobs.  Keep it fixed as the scaffold so you vary only the model.[6][7]

## Hypotheses

1. **H1, the Pareto claim:** on SME-relevant agent tasks, a cheaper open-weight model sits on the cost–reliability Pareto frontier for many task families but not all. The gap depends on the task type, which predicts when cheaper is enough.
2. **H2, the reliability claim:** the cost ranking changes once you score on pass^k (success on all k repeats) and not on single-run accuracy. τ-bench found that top agents with about 61% single-run success had pass^8 below 25%.  A cheap model with better consistency can beat an expensive model that is smarter on average.[8]
3. **H3, the effective-cost claim:** "price per token" misleads. The real metric is cost per successful task. It counts retries, long reasoning, and tool loops, and it is where a cheap model can lose or win.
4. **H4, the routing claim:** a simple rule, such as cheap model first and escalate on a failed check, gets close to the expensive model's reliability at a fraction of the cost.

## What others haven't done

Cost-aware agent evaluation exists, but I found only pieces of it:

- *AI Agents That Matter* showed agents with similar accuracy can differ about 100× in cost. [llm-releases](https://www.llm-releases.com/models/inkling-2-mini)
- An ACL 2026 SRW paper did Pareto analysis of ReAct variants, but with one model (Gemini 2.5 Flash) and three academic benchmarks.[10]
- NeurIPS 2026 work on cost-aware tool routing used cost-aware Pareto metrics. [github](https://github.com/nousresearch/hermes-agent)
- τ-bench provides pass^k.[12]

I did not find any of these combined into a single study with an SME persona, a many-task suite, and open-weight versus frontier models. That is the gap. I did not do an exhaustive literature search, so verify it before you claim novelty. Likely contributions:

- A persona-grounded suite of about 10 task families with many items each.
- Cost per successful task and pass^k reported together on one Pareto chart.
- A map of which task types tolerate cheap models.
- A case-study validation of a practitioner's real choice.
- Malaysian and ASEAN SME context, such as Bahasa Malaysia/English code-switching, SST, and PDPA. This is where you'd be unusually well placed.

## The 10 task families

Each family has 60–100 items, so roughly 800 in total.

| # | Task family | Why SMEs need it | Scoring |
|---|---|---|---|
| 1 | Customer support with policy (τ-bench style) | Refunds, bookings, policy adherence | Final database state |
| 2 | Invoice and receipt extraction to structured JSON | Bookkeeping | Exact field match |
| 3 | Spreadsheet and CSV analysis with tools | Sales and inventory questions | Numeric answer |
| 4 | Bahasa Malaysia/English code-switched messages | WhatsApp customers | Rubric and LLM judge with human spot-check |
| 5 | Tool-call accuracy and argument fidelity | The agent's core job | Schema and call match |
| 6 | Long-document Q&A (contracts, SOPs, tenders) | Grounded retrieval | Answer plus citation check |
| 7 | Marketing copy under constraints (tone, length, claims) | Daily content | Checklist |
| 8 | Safety and guardrails: prompt injection, PII leaks, refusal calibration | Critical risk | Attack success rate and over-refusal |
| 9 | Multi-step workflows over 10+ steps (scheduling, ordering, reporting) | Autonomy | Goal-state check |
| 10 | Calibration and "know when to escalate" (abstain or ask a human) | Costly mistakes | Escalation precision and recall |

Tasks 1, 5, 9, and 10 are the "critical and nuanced" ones where I expect cheap models to break. Task 8 matters most for your safety credibility.

## Dataset scale

The point is to make "hundreds" statistically meaningful. Do this:

- **Items:** 10 families × 80 items = 800 base items. Add 2–3 paraphrase or perturbation variants per item, for example typos, code-switching, or injected noise. That gives about 2,400 variants.
- **Trials:** 5 runs per item, and 8 on the critical families (1, 5, 8, 9).
- **Models:** 4–6. Include the cheap open-weight model (Inkling) at two effort levels, a mid-tier model, and one or two frontier models.
- **Result:** about 800 items × 5 trials × 5 models ≈ 20,000 episodes. With variants, it is roughly 60,000 or more.

Repeats multiply cost linearly, so 5 repeats cost 5× a single pass.  Run a pilot of 20 items per family first and extrapolate the budget before you commit.[8]

## Workflow

1. **Pre-register.** Write the hypotheses, metrics, and analysis plan before the first run, and date-stamp it in the repo.
2. **Build datasets.** Mix synthetic generation, hand-written seeds, and Malaysia-specific cases. Hold out a test split, because contamination weakens results.
3. **Harness.** Use [Inspect AI](https://inspect.aisi.org.uk/), which supports agent evals, sandboxes, and external agents.  It also has 200+ pre-built evals you can reuse.  Wrap Hermes as the fixed scaffold. [hermes-agent.nousresearch](https://hermes-agent.nousresearch.com/)
4. **Runner on BoxCompute.** Run a queue (for example a SQLite or Postgres job table), make each episode resumable, and apply rate-limit backoff. Log every episode's prompt, tool calls, output, tokens in and out, latency, and cost.
5. **Metrics.** Report pass@1, pass^k, cost per successful task, tokens per success, latency, escalation correctness, and 95% bootstrap confidence intervals. Check the LLM judge against human labels on about 10% of items.
6. **Analysis.** Draw a Pareto frontier per family and overall. Test the routing policy (H4) offline from the logged data, which costs nothing extra.
7. **Write-up.** Report negative results and the families where Inkling loses.

## Live dashboard

- **Stack:** FastAPI or Streamlit reading the same database. BoxCompute VMs can serve up to three ports on HTTPS preview links, but each link lasts only one hour.  For a days-long public view, put a reverse proxy or tunnel in front instead.[2]
- **Panels:** a live feed of agent input, output, and tool calls, with a filter by model and task. Add a Pareto scatter with accuracy against cost per success that updates as episodes finish. Add pass^k curves per model, a cost burn-down, a progress bar per family, and a failure-mode tag breakdown.
- **Safety:** redact PII and keys before display. Never expose raw logs publicly if any customer-like data is real.

## Risks to note in the paper

- Provider pricing and model versions change fast, so record dates, versions, and prices at run time.
- The simulated user and judge models bias results. τ-bench rows all used one fixed simulator, a known limitation. [reveneau](https://reveneau.com/guides/ai-agent-evals/agent-reliability-across-repeated-runs)
- A single anecdote (Hermes with Inkling) is motivation, not evidence.
- Effort or reasoning settings confound cost comparisons, so test them as a separate factor.

## Immediate next steps

1. Confirm the "Nvidia model" meaning and the exact Inkling variant.
2. Pick the 5 models and check their API prices.
3. Draft the pre-registration. I can write it as a document if you'd like.
