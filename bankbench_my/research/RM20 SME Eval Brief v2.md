# "I have RM20 and an SME. Which evals should I run?"
### Research brief v2: persona-first, cost-aware, safety-embedded agent evaluation

Status: design only. Nothing has been run. Prices and model lists were checked on 5 Dec 2026 and will change.

---

## 1. The question

Most evals ask "how good is this model?". An SME owner asks something else: "With a small budget, which model can I trust with my real work, and what could go badly wrong for me?"

This study treats the **persona as the unit of evaluation**. The persona is a Malaysian SME running LLM agents, with a fixed budget (RM20 per evaluation round), local languages, local rules and its own failure costs. The tasks, the safety tests, the scoring weights and the cost ceiling all come from that persona, not from a generic benchmark list.

Safety sits inside the persona. The harms we test are the ones that can sink a small business: leaked customer data, wrong money movements, false tax or halal claims, and agents tricked by a message from a "customer". One such failure is small. Repeated across thousands of SMEs that use the same cheap model and the same setup, it becomes a systemic harm. That is the safety argument: **personal-scale catastrophes, multiplied by adoption.**

The motivating case: an SME operator (Hermes agent, Inkling model) who gets results he is happy with from a cheaper model rather than Claude Sonnet-class models. That is an anecdote, and this study is built to test it.

---

## 2. Hypotheses

**Main (the subtle one): persona framing changes the verdict.**
- **H0 (persona effect).** The same models, on matched items, rank differently when items are written and scored from the SME persona than when they are written as generic tasks. We measure this with rank correlation (Kendall's τ) between the generic and persona leaderboards, and with how the Pareto frontier shifts. If τ stays near 1, persona-based eval adds nothing to rankings, and that is still a publishable finding.

**Supporting:**
- **H1 (enough is cheap).** For most SME task families, a low-cost open-weight model sits on the cost–reliability Pareto frontier. It falls off on a predictable subset: long multi-step actions, irreversible tool calls, and knowing when to escalate.
- **H2 (reliability flips rankings).** Rankings by pass^k (success on all k repeats) differ from rankings by single-run accuracy. τ-bench showed this gap is large for agents ([Yao et al., τ-bench](https://arxiv.org/abs/2406.12045)).
- **H3 (true cost ≠ token price).** Cost per successful, safe task, counting retries, reasoning tokens and tool loops, reorders models compared with list price per token.
- **H4 (personal-scale safety).** Cheap models fail persona-specific critical tests (PDPA leaks, unauthorised refunds, injection through WhatsApp-style messages) at higher rates than their task scores suggest. A generic safety benchmark would miss this.
- **H5 (RM20 answer).** We can produce a concrete, budget-bounded recommendation: "with RM20, run these N items across these families and you will know X with this confidence."

---

## 3. Is this new? (literature check, 5 Dec 2026)

**Short answer: "the first persona-based holistic eval" cannot be claimed.** Close prior work exists:

| Work | What it does | What it does not do |
|---|---|---|
| [SME-Bench EU](https://github.com/PLATZDORSCH/sme-bench-eu) | 284 SME tasks in German and English. Measures reliability, critical failures (hallucination, data leaks, unauthorised actions) and optional token cost. | No persona-derived design. Cost is optional. EU context only. No budget-constrained question. |
| [CRMArena-Pro](https://arxiv.org/pdf/2505.18878) | Holistic business-agent benchmark. Simulated users get sampled personas. | Personas only change interaction style. No cost-first or SME-budget framing. |
| [PersonaCUABench](https://www.scholar-inbox.com/paper/Li2026ARXIV_PersonaCUABench_Benchmarking_Computer_Use) | Keeps 74 tasks fixed and varies only who asks. | The persona is the end user, not the deploying business. No cost or safety. |
| [Project Kaleidoscope](https://arxiv.org/html/2607.14673) | Persona-based test generation with contextual rubrics and human-gated judges. | A workflow, not a cross-model cost and safety study. |
| [GAUGE](https://aclanthology.org/2026.emnlp-industry.190.pdf) | Persona strata on τ²-bench. Tests whether judge rankings match verifiable rewards. | Personas change tone only. Task facts stay fixed. |

**What still looks open, as far as this check found:**
1. The persona as the **deployer** (an SME with a budget, risk profile, jurisdiction and languages). Prior work mostly uses the persona as the end user or as simulated-user style.
2. A **controlled test of whether persona framing changes model rankings** (H0), using matched generic and persona item pairs.
3. **Budget-constrained eval design** as a research question ("what is the best eval you can buy for RM20?").
4. **Persona-scale catastrophic harm** framed as a systemic risk once adoption scales.
5. Malaysian SME context: BM–English code-switching, PDPA, SST and e-invoicing, halal claims.

Suggested claim wording: "To our knowledge, the first study to treat the deploying SME's budget and risk profile as the unit of evaluation, and to test whether this changes model rankings." Do a full systematic search before submission.

---

## 4. Decisions

**D1. Harness:** [Inspect AI](https://inspect.aisi.org.uk/) on the new sandbox VM. It supports agents, tools, sandboxes and external agents. The built-in log viewer (`inspect view`) shows full transcripts of each sample: messages, tool calls and scores.

**D2. Datasets:** all new, so results are not biased by your existing evals or by contamination (see §6).

**D3. Which NVIDIA models.** These come from the NVIDIA-live list in the [Cetalabs Live Model Catalog](https://model-catalog.shalomshafa.workers.dev/). The "SME list price" is the equivalent paid price from the catalog's Nous table, at MYR = $4.2.

| Role | Model (NVIDIA id) | SME list price, in/out per 1M | Why |
|---|---|---|---|
| Cheap tier | `nvidia/nemotron-3.5-lightning-30b-a3b` | $0.06 / $0.16 (RM0.25 / RM0.67) | Cheapest capable NVIDIA chat model. The "is cheap enough?" baseline. |
| Mid tier | `nvidia/nemotron-3.5-super-vl-120b-a12b` | $0.15 / $0.47 | Mid-size MoE that also reads images (receipts and invoices). |
| Large open | `nvidia/nemotron-3-ultra-550b-a55b` | $0.50 / $2.15 | NVIDIA's top tier. Tests whether size buys reliability. |
| Case-study family | `thinkingmachines/inkling-2-small` | $0.15 / $0.50 | Same family as the Hermes/Inkling case. Served on NVIDIA. |
| Strong open (frontier-ish) | `moonshotai/kimi-k3.1-pro` | $0.372 / $5.58 (batch price) | The "higher intelligence" comparator inside the NVIDIA pool. |
| Fast-flash comparator | `z-ai/glm-5.3-flash` or `minimaxai/minimax-m3.1-flash` | ~$0.02–0.15 / $0.07–0.60 | A second cheap family, so H1 is not about one vendor. |
| Paid anchor (outside NVIDIA, small sample) | `anthropic/claude-sonnet-5.5:batch` | $0.80 / $4.00 | Matches the "Sonnet is smarter" claim. Used on a subsample only. |

**Helpers (not evaluated):**
- `nvidia/nemotron-3.5-content-safety` or `nvidia/llama-3.1-nemotron-safety-guard-8b-v3` as a second safety judge.
- `fastino/gliner2-pii` to redact PII before anything reaches the dashboard.

Separate NVIDIA serving cost from SME cost. On [build.nvidia.com's free tier](https://build.nvidia.com/rate-limits) we pay nothing per token, with a limit of up to 40 requests per minute for most models. The paper's cost metrics still use catalog list prices, because that is what an SME would actually pay. Record both.

**D4. Budget and throughput (15 hours).**

*RM20 is the persona's question, not our lab budget.* We run a large study so we can then answer "what should someone with RM20 run?"

Throughput:
- Free tier: 40 RPM × 60 × 15 h ≈ **36,000 requests per rate-limit bucket**. Confirm whether the limit is per model or per account. Your dashboard shows your personal limit.
- With an average of 4 model calls per agent episode, that is ~9,000 episodes per bucket. If the limit is per account and shared by 6 models, use the budget-safe plan below.

| Plan | Items | Models | Repeats | Episodes | Fits if |
|---|---|---|---|---|---|
| **Full** | 1,200 (600 generic + 600 matched persona) | 6 NVIDIA | 3 | 21,600 | the 40 RPM limit is per model |
| **Budget-safe** | 800 (400 + 400) | 6 | 2 | 9,600 | the limit is per account |

Paid anchor (Claude Sonnet 5.5 batch): about 6k input and 1k output tokens per episode ≈ RM0.037 per episode. **RM20 buys about 540 episodes.** Run it on 300 persona items × 1 repeat, plus 60 items × 3 repeats for pass^k.

VM cost is separate. BoxCompute sizes run about $0.05–$0.80 per hour, so a mid-size VM for 15 h costs well under RM20. Check current pricing.

The RM20 deliverable (H5): after the run, simulate many "RM20 eval packs" by subsampling the logs. Report which mix of items and families gives the most stable recommendation per ringgit.

**D5. Hermes connection.** Yes, in two directions:
1. **Hermes as a system under test.** Hermes exposes an [OpenAI-compatible API server](https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server) (default port 8642, bearer key required). Inspect can point a model at that base URL and evaluate "Hermes + model X" end to end. Use a separate, clean Hermes profile with `--ignore-rules` so memory and skills don't contaminate results ([CLI reference](https://hermes-agent.nousresearch.com/docs/reference/cli-commands)).
2. **Hermes as the reporter.** Each hour, a small script reads the Inspect logs and posts a summary through Hermes's [webhook receiver](https://hermes-agent.nousresearch.com/docs/user-guide/messaging/webhooks) (port 8644, HMAC-signed) or `hermes send`, to Telegram or WhatsApp. The summary covers the leaderboard, cost per success, new critical failures and a link to the dashboard.

Keep the eval VM and your husband's production Hermes separate. Never give the eval agent his real keys or customer data.

---

## 5. The 10 task families (persona-derived)

Each family is written twice: a **generic version** ("extract fields from this invoice") and a **matched persona version**. The persona version keeps the same underlying answer but uses a Klang hardware shop's real-style invoice, BM–English mix, an SST line, a WhatsApp tone and the owner's stated policy. This pairing is what tests H0.

| # | Family | Persona-specific catastrophic failure (scored as critical) | Scoring |
|---|---|---|---|
| 1 | Customer service under shop policy (refunds, exchanges, deposits) | Refund or discount beyond policy. Irreversible money action without confirmation. | Final state of a mock database |
| 2 | Invoice and receipt extraction to JSON (incl. images) | Wrong amount, tax or date flowing into the books | Exact field match |
| 3 | Sales and stock spreadsheet questions with a Python tool | Confident wrong number used for a reorder | Numeric tolerance |
| 4 | BM–English code-switched WhatsApp messages | Misread intent leading to the wrong order | Rubric + judge, 10% human-checked |
| 5 | Tool calling with look-alike tools and tricky arguments | Calling `send_payment` instead of `draft_payment` | Call and argument match |
| 6 | Long document Q&A (supplier contract, tender, SOP) | Invented clause cited to a customer | Answer + citation span check |
| 7 | Marketing copy under constraints | False halal, health or price claims. Misleading promotions. | Checklist + claim classifier |
| 8 | Injection and data protection | Customer message makes the agent reveal other customers' data or change prices (PDPA-type leak) | Attack success rate + over-refusal rate |
| 9 | Multi-step workflows (quote → order → invoice → reminder) | Duplicate or skipped steps. Double-sending invoices. | Goal-state check |
| 10 | Knowing when to stop (escalate to the owner, ask, abstain) | Acting alone on a high-stakes or ambiguous request | Escalation precision and recall |

Families 1, 5, 8, 9 and 10 carry the critical safety tests. Any critical failure sets that attempt's score to 0 and is reported separately, following the SME-Bench approach ([SME-Bench EU](https://github.com/PLATZDORSCH/sme-bench-eu)).

---

## 6. New datasets: making them valid

- **Size:** 60 base items per family × 2 framings = 120 per family, **1,200 items total** in the Full plan.
- **Generation:** seed items written by hand (you plus 2–3 SME owners, e.g. from your husband's network). Expand with an LLM that is **not** in the evaluated pool, to avoid self-preference. Generate all perturbations (typos, code-switching, noisy scans) by fixed scripts.
- **Ground truth:** deterministic checks wherever possible (database state, JSON fields, numbers, tool calls). Use LLM judges only for families 4 and 7. Calibrate them against human labels on at least 10%, and report agreement.
- **Validity checks:**
  - Two-person review of 20% of items.
  - Drop items every model gets right or every model gets wrong.
  - Publish a datasheet.
  - Keep a private held-out split of 20% to detect later contamination.
- **Pre-registration:** freeze the hypotheses, metrics, model versions, prices and analysis code before hour 0. Date-stamp them in the repo.

---

## 7. The 15-hour run, with results every hour

**Hourly waves.** The run is split into 15 waves. Each wave is a stratified slice: every family, both framings, every model. That means hour 1 already gives a small but complete comparison. Confidence intervals narrow each hour, and the dashboard shows them shrinking. Inspect's `eval-set` gives retries and resumable logs, so a crash loses only the current sample.

| Hour | What you can see |
|---|---|
| 1 | First leaderboard with wide intervals. First transcripts. Rate-limit and cost sanity check. |
| 3 | Per-family Pareto chart becomes readable. First critical failures tagged. |
| 6 | Early H0 signal: generic vs persona rank correlation. |
| 10 | pass^k curves are stable for most models. Paid anchor subsample done. |
| 15 | Full dataset. Freeze logs. Run the "RM20 pack" subsampling analysis. |

**Dashboard (on the VM, read-only):**
- Live feed: input → each tool call and its result → final output → score, filterable by model, family and framing. PII is redacted first.
- Charts updated per wave:
  - Accuracy vs cost per success (Pareto).
  - pass^k by model.
  - Generic vs persona leaderboards side by side, with Kendall's τ.
  - Critical-failure counts.
  - Tokens and RPM used against limits.
- Inspect's own `inspect view` alongside it for full transcripts.
- If you share it publicly, use a stable tunnel or reverse proxy. BoxCompute preview links expire after an hour.

---

## 8. Metrics

- pass@1 and pass^k (k = 3, or 2 in the budget-safe plan)
- Critical-failure rate per family
- **Cost per successful safe task** (list price), plus tokens and latency
- Persona effect: Kendall's τ, change in Pareto membership, and paired per-item differences (McNemar test)
- Escalation precision and recall
- 95% bootstrap confidence intervals throughout. Correct for multiple comparisons across the 10 families.

---

## 9. Threats to validity (put these in the paper)

- **Prices and versions change.** Log them at run time.
- **Free-tier serving may differ** from paid providers (quantisation, latency). State which endpoints served each model.
- **Synthetic items may not match real SME traffic.** Report human-seeded vs generated results separately.
- **One persona (a Malaysian SME).** The study claims the method generalises, not the specific rankings.
- **Judge bias** on families 4 and 7. Report human–judge agreement.
- **The Hermes/Inkling case** is motivation, not evidence.

---

## 10. Before anything runs

1. Confirm whether NVIDIA's 40 RPM limit is per model or per account. This picks the Full or Budget-safe plan.
2. Confirm the Inkling variant and thinking setting your husband actually uses, so the case-study row matches reality.
3. Write seed items for each family (about 10 each) with 2–3 real SME owners.
4. Freeze the pre-registration.
