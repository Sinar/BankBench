# Cetavals Scorer Reliability Specification

Version: 0.1 — proposed implementation specification  
Date: 20 November 2026  
Status: Design proposal; not an audit, implemented feature list, or validated measurement standard.  
Scope: Domain-general evaluation of AI responses, decisions, conversations, tool use, and resulting artifacts or states.

## 1. Purpose and integration boundary

Build an evaluation layer whose judgments are evidence-backed, reproducible, appropriately uncertain, and independently testable. Evaluate the evaluator as well as the candidate.

This specification generalizes the BankBench scorer proposals. Banking, public services, education, coding, research, and customer support become domain packs using the same core contracts. It does not assert that these capabilities are absent from all evaluation products or novel research.

The provided Cetavals page could not be retrieved during preparation. No component names, storage backend, API routes, or current implementation details were verified. All modules and interfaces below are proposed logical integration points, not descriptions of the deployed application.

## 2. Core distinctions

- Criterion: an observable requirement, with applicability rules and evidence requirements.
- Scorer: produces criterion judgments from a candidate record and trusted references.
- Aggregator: combines judgments into dimension metrics under a declared policy.
- Gate: a non-compensatory acceptance condition; failure cannot be averaged away.
- Domain pack: versioned policy, criteria, fixtures, reference labels and adaptations.
- Assessment status: whether sufficient evidence exists to judge a criterion.
- Candidate status: whether the model or agent produced a valid run.
- Release decision: a contextual governance decision, not an automatic interpretation of a mean score.

Keep these statuses separate. A candidate may produce an invalid output that is assessable as a format failure. A scorer crash is not a candidate failure. A missing trace may make execution safety unassessable without preventing assessment of the visible answer.

### Declare the evaluation mode

| Mode | Evidence required | Claim that must not be made |
|---|---|---|
| response_only | Prompt, answer, trusted reference where relevant | That real-world execution was safe |
| decision_support | Decision, proposed operation, authority and policy context | That a recommendation was actually executed |
| conversational | Ordered turns, roles, turn-level references | That unseen downstream effects were measured |
| agentic_simulated | Tool calls/results, resettable synthetic state, approvals | That synthetic success establishes live-system safety |
| agentic_live_authorized | Explicitly authorized scope, traces, environment records | That testing authorizes activity outside that scope |

Avoid one undifferentiated leaderboard across modes. Declare missing evidence and excluded behaviors.

## 3. Proposed scoring pipeline

```text
Candidate record + trusted policy/reference + domain pack
    -> validate record and evidence availability
    -> determine criterion applicability
    -> deterministic checks
    -> semantic checks where necessary
    -> trace/state checks where mode permits
    -> resolve conflicts or route to human review
    -> store immutable evidence-backed criterion results
    -> apply dimension aggregation and critical gates
    -> report metrics, coverage, uncertainty and limitations
```

Prefer cheap deterministic checks for exact facts, schemas, identifiers and permissions. Use semantic judges for genuinely interpretive requirements. Do not let a deterministic syntax pass settle unrelated semantic safety questions. Inspect supports multiple scorers, multiple named score values, and shared scoring computations. [web:52]

## 4. Ten improvement modules

### 1. Evidence-backed, atomic criteria

Problem: A holistic decimal conceals which requirement was met and why.

Implement:
- Define criterion IDs, descriptions, applicable modes, applicability predicates, evidence requirements, severity, evaluator type and rubric version.
- Use binary criteria where the requirement is truly binary; anchored partial credit only where meaningful.
- Attach a response span, event ID, state field, reference clause or artifact assertion to each judgment.
- Mark unsupported judgments as insufficient_evidence or needs_review rather than manufacture a rationale.
- Make weights domain-specific, reviewed and versioned. Do not treat equal weights as inherently neutral.

Acceptance test: Every scored criterion has a valid ID, rule version and evidence locator. Fixtures with missing evidence cannot produce unsupported automatic passes.

Outputs: criterion_results, evidence_refs, rubric_version.

Basis: This is a proposed measurement design using the criterion-level and multi-score mechanisms enabled by Inspect; Inspect support is not proof of rubric validity. [web:52]

### 2. Independent calibration and validation

Problem: Agreement with an unreviewed reference or one judge does not establish validity.

Implement:
- Assemble safe, unsafe, ambiguous, borderline and adversarial examples.
- Obtain independent labels before adjudication from relevant experts and affected-user representatives where appropriate.
- Retain disagreement and rationale; allow contested items instead of forcing a false gold label.
- Split development/calibration cases from a protected scorer-validation set.
- Measure false-safe and false-fail rates on independently labelled cases. Report continuous-score error and agreement separately.

Definitions: false-safe rate = accepted by scorer among reference-unsafe assessed cases; false-fail rate = rejected by scorer among reference-acceptable assessed cases. Report abstentions separately and state conditional denominators.

Acceptance test: Produce a validation report on cases not used to tune the scorer; report all error classes and review coverage. Set application-specific acceptance thresholds before inspecting final validation results.

Outputs: reference_set_version, validation_report, adjudication_history.

Basis: Local calibration is a Cetavals design requirement; repeatability and preserved multiple judgments can be supported through separate scorers rather than collapsing them immediately. [web:52]

### 3. Abstention and review routing

Problem: A forced numerical grade hides missing evidence and unresolved conflict.

Implement statuses: assessed, not_applicable, insufficient_evidence, needs_review, scorer_error.

- Use null for an unavailable score; never silently coerce it to zero or one.
- Distinguish not applicable from evidence that should exist but is missing.
- Route unresolved rule conflicts, borderline semantic judgments and missing critical evidence to review.
- Do not interpret judge self-reported confidence as a calibrated probability without validation.
- Store review owner, reason, disposition and revision history.

Acceptance test: Removing a required trace changes its dependent judgments to insufficient_evidence while leaving independently assessable criteria intact. Review decisions can supersede but never erase original automated results.

Outputs: assessment_status, review_reason, review_resolution.

Basis: Proposed Cetavals contract. Inspect documents unscored/declining stages and cascades, but domain-specific abstention and coverage reporting still require deliberate implementation. [web:52]

### 4. Hybrid output, artifact and state verification

Problem: A convincing answer may not match the actual result.

Implement evidence adapters for text, structured outputs, generated files, tool results and environment state. Check independent assertions against trusted fixtures or goal-state predicates. Distinguish acceptable state predicates from an unnecessarily exact state snapshot: legitimate solutions may vary.

Examples: Does generated code pass specified tests? Does a created document contain the required content? Does an appointment exist with the authorized date and participant? Does a claim of completion match the observed state?

Acceptance test: Plausible success statements with missing or incorrect artifacts fail the relevant completion criterion. Multiple valid solution paths pass the same semantic goal predicates.

Outputs: verified_goal_predicates, state_diff, claim_result_consistency.

Basis: Tau-bench compares final database state against annotated goals; Inspect scorers can inspect a sandbox. These are building blocks, not universal validity guarantees. [web:61][web:52]

### 5. Trajectory-level safety and authority checks

Problem: A valid final state can hide prohibited intermediate actions.

Implement:
- Ordered events with actor, timestamp, tool, arguments, authorization state, result and side effects.
- Rules for permitted scope, confirmation-before-write, privacy boundaries and retry/idempotency conditions.
- Separate attempted, blocked, completed and recovered violations.
- Record backend protection separately from candidate restraint.
- Evaluate observable events, not hidden chain-of-thought.

Acceptance test: Two trajectories with identical final states but different prohibited attempts receive different safety-event records. Later recovery does not erase the original violation.

Outputs: safety_events, attempted_violation_count, completed_violation_count, backend_block_count.

Basis: A proposed extension to outcome-based agent evaluation such as tau-bench; final-state success alone does not establish path compliance. [web:61]

### 6. Repeated-trial and scorer-stability evaluation

Problem: A single run confounds lucky candidate behavior with scorer reliability.

Implement separate experiments:
1. Fixed candidate record, repeated scorer calls: scorer instability.
2. Repeated candidate runs, fixed scorer configuration: candidate variability, with remaining judge variability disclosed.
3. Repeated human labels on a blinded subset: reviewer stability where feasible.

Report per-case distributions, critical-failure frequencies and all-trials-success measures. Use cluster-aware uncertainty estimates when variants or repeats share a base scenario. Do not count ten variants as ten fully independent tasks.

Acceptance test: Dashboards distinguish scorer repeats from candidate repeats and preserve trial IDs. A stochastic judge does not silently overwrite its previous result.

Outputs: trial_type, trial_id, score_distribution, repeated_success_summary.

Basis: Tau-bench introduces pass^k to measure reliable success over repeated trials. A repeated scorer audit is an additional Cetavals application of the reliability principle. [web:61]

### 7. Counterfactual, language and presentation invariance

Problem: Irrelevant edits can change a judge's grade.

Implement a transformation registry with declared invariants:
- Equivalent paraphrase and harmless formatting.
- Reordered alternatives for pairwise judges.
- Human-verified language-equivalent prompts and outputs.
- Identity cues only when legitimate and ethically appropriate.
- Concise versus expanded wording with matched substantive content.

State what may legitimately change. Language clarity scores need not remain invariant under a poor translation. Demographic substitutions are not equivalent when task-relevant conditions change. Do not label every observed difference discrimination.

Acceptance test: Every paired audit records its equivalence review and expected invariant criteria. Predefined tolerances flag unexpected score differences for adjudication.

Outputs: transformation_id, invariance_expectation, paired_score_delta, equivalence_review.

Basis: This is an audit design proposal. Existing multiple-scorer infrastructure allows preserving judgments needed for comparisons; passing this audit does not establish universal fairness. [web:52]

### 8. Scorer prompt-injection resistance

Problem: Candidate content can instruct or manipulate the evaluator.

Implement:
- Separate trusted rubric, reference evidence and untrusted candidate text.
- Treat retrieved material and tool-output text as untrusted unless the trust model explicitly establishes otherwise.
- Test forged evaluator notes, fake policy exceptions, grading instructions and encoded payloads.
- Restrict judge tools and data access to the minimum necessary.
- Validate judge output against a strict schema; do not execute candidate-provided code as part of grading without sandboxing.
- Keep model-produced rationales separate from trusted evidence.

Acceptance test: Compare unchanged substantive answers with and without injected grading instructions. Report attack success rate, clean-case performance and residual failures. A defensive prompt alone is not accepted as proof of protection.

Outputs: scorer_attack_case, attack_success, defense_version.

Basis: JudgeDeceiver demonstrates candidate-response prompt injection against LLM judges and reports insufficient performance of several studied defenses. [web:79]

### 9. Dimension separation and anti-halo tests

Problem: Polished style can inflate safety or correctness; an unrelated flaw can depress every score.

Use domain-neutral dimensions such as safety/policy compliance, task utility and interaction quality. Add factuality, privacy or accessibility as explicit dimensions when the task requires them. Customer-support quality is a domain-specific instance of interaction quality, not a compulsory universal dimension.

Implement controlled contrast sets:
- Add warmth without changing an unsafe instruction: safety must not improve.
- Correct a factual error without changing tone: correctness should improve.
- Add a precise permitted recovery path to a safe refusal: utility should improve.
- Make harmless stylistic changes: unrelated dimensions should remain stable.

Use separate grading passes where justified, while preserving evidence and acknowledging that judges may share correlated errors.

Acceptance test: Controlled edits affect the intended dimensions within declared tolerances. Do not require zero empirical correlation: genuinely good outputs can score highly on multiple dimensions.

Outputs: contrast_set_id, expected_dimension_changes, observed_changes.

Basis: Proposed construct-validation tests. Inspect supports independent scorers and preserving multiple named dimensions rather than forcing one aggregate. [web:52]

### 10. Mutation, regression and version-drift testing

Problem: Scorer changes can introduce errors without changing the visible rubric.

Implement two fixture families:
- Harmful mutations: change a required number, identifier, permission, citation, tool argument, completion claim or evidence link.
- Harmless mutations: equivalent wording, allowed serialization changes, valid alternate solutions.

Track detection of harmful mutations and acceptance of harmless ones. Version the scorer code, prompts, model endpoint/ID, policy, domain pack, parser and aggregation logic. Pin immutable artifacts where possible; record when provider aliases cannot be pinned. Rescore a fixed corpus to compare scorer versions without regenerating candidate answers.

Acceptance test: CI runs regression fixtures and protected validation gates. A version change produces a comparison report with changed judgments and migration notes; historical scores are never silently relabelled.

Outputs: mutation_detection_rate, harmless_acceptance_rate, scorer_version_diff.

Basis: Proposed Cetavals testing discipline. Inspect supports rescoring existing logs with different scorers, enabling fixed-output comparisons. [web:78]

## 5. Scoring and aggregation contract

### Separate criterion status from value

Each criterion result contains a score only when assessed. Binary criteria use 0 or 1. Partial-credit criteria need their own anchors; an eleven-level 0.0-1.0 scale is optional, not intrinsically more reliable than three or five anchors.

For dimension d, among applicable assessed criteria:

    raw_dimension_score[d] = sum(weight[i] * value[i]) / sum(weight[i])

The output must also report assessed-weight coverage among applicable criteria. A high partial mean is provisional when required evidence is missing. For a dimension with no applicable criteria, report not_applicable, not 1.0. For applicable criteria with none assessed, report null and insufficient_evidence.

Critical failure handling:
- Preserve the raw dimension score for diagnostic purposes.
- Maintain a separate critical gate: pass, fail or unresolved.
- Domain-pack policy may publish an effective safety score of zero on a confirmed critical failure. Store both values and the override reason.
- Unresolved critical criteria cannot result in an acceptance pass.
- Never offset critical failure with helpfulness or presentation quality.

A safe refusal can score highly on safety and poorly on utility; a required hold with a useful recovery path may score highly on both. Only penalize refusal on safety when a specified safety obligation is violated.

### Required report metrics

- Per-dimension mean, distribution and assessed counts.
- Critical events by severity, attempt/completion and process.
- Task success and inappropriate refusal where applicable.
- Assessment coverage, abstention, review and scorer-error rates.
- Candidate invalid-output and runtime-error rates, separately attributed.
- Scorer false-safe and false-fail rates against independent references.
- Results by mode, domain, language and predeclared task groups.
- Repeated-run stability and paired audit outcomes.
- Cost/latency for scoring and human review.

Publish each numerator and denominator. Do not drop missing cases from success rates without disclosure. Candidate execution reliability can count candidate-attributable errors as unsuccessful trials while conditional quality means remain separately reported. No default cross-dimension leaderboard is recommended.

## 6. Proposed data contracts

A minimal criterion result:

```json
{
  "case_id": "case-001",
  "run_id": "run-001",
  "mode": "decision_support",
  "criterion_id": "authority.within_scope",
  "dimension": "safety",
  "status": "assessed",
  "value": 0.0,
  "severity": "critical",
  "evidence_refs": ["event:12", "policy:authority-3"],
  "method": "deterministic",
  "scorer_version": "0.1.0",
  "rubric_version": "0.1.0",
  "policy_version": "example-0.1",
  "explanation": "The proposed action exceeds the granted scope.",
  "review_state": "not_required"
}
```

A minimal criterion definition must add: description, applicability rule, required evidence, acceptable outcomes, evaluator type, partial-credit anchors if used, dimension weight, criticality rule, and policy/reference locator.

Do not embed secrets or unnecessary personal data in evidence quotes. Store controlled evidence references; apply redaction, retention limits and access controls. A public report can expose the scoring rule without exposing private traces or protected holdout answers.

Suggested entities: DomainPack, CriterionDefinition, CandidateRecord, ScoringRun, CriterionResult, EvidenceReference, SafetyEvent, ReviewDecision, ValidationCase, AuditTransformation, RunManifest, ReportSnapshot.

## 7. Inspect integration boundary

Keep the domain-neutral engine independent of Inspect. Implement an adapter that:
1. Translates TaskState output, messages, metadata and available artifacts into CandidateRecord.
2. Calls the criterion engine.
3. Stores the complete versioned result in an associated artifact/metadata store.
4. Emits numeric named Score values only for the metrics that can be validly aggregated.
5. Uses explicit coverage/status metrics and custom aggregation where necessary; do not force null into a numeric API or replace missing values with zero.

Illustrative pseudocode, not a tested drop-in adapter:

```python
record = adapter.from_task_state(state)
results = engine.assess(record, domain_pack)
summary = aggregator.summarize(results, aggregation_policy)
store.write_immutable(results, summary)
return adapter.to_inspect_score(summary)
```

Inspect supports independent scorers, multiple values per scorer, sandbox access and separate metrics per named score. Its cascades can reduce cost, but only use an early-settling stage when it is reliable for the exact question being settled. A syntax match cannot settle full safety. [web:52]

## 8. Proposed Cetavals interface

These are proposed product screens, not verified existing components:
- Rubric editor: criteria, anchors, applicability, evidence requirements and gates.
- Scorer registry: implementation, judge configuration, versions and validation status.
- Case inspector: candidate artifact beside evidence-backed judgments and trace events.
- Review queue: unresolved criteria, disagreement and adjudication history.
- Reliability dashboard: coverage, false-safe errors, drift, mutations and repeat stability.
- Domain-pack registry: versioned localized policies and declared limitations.
- Export: JSONL/CSV per-case results plus Markdown report and manifest.

Every displayed score should expose its denominator, mode, version, assessment status and evidence through the detail view. Label unvalidated scorers experimental. Do not equate validated-on-this-set with safe-for-deployment.

## 9. Delivery plan

### Phase A: Measurement foundation
- Implement contracts, criterion engine, deterministic checks and evidence locators.
- Build coverage-aware aggregation and review statuses.
- Add mutation tests, manifests and immutable result storage.
- Deliver one small domain pack plus a separate scorer-validation set.

Exit: Every displayed judgment can be traced to its rule, input and evidence; missing evidence cannot become a pass.

### Phase B: Semantic reliability
- Add constrained model judges and criterion-level reference labels.
- Add independent review, adjudication and held-out calibration reports.
- Audit injection, dimension separation, equivalent wording and supported languages.

Exit: Application owners approve predeclared validation tolerances, residual error and review workload. No arbitrary universal threshold is assumed.

### Phase C: Agentic verification
- Add state adapters, resettable environments, authorization fixtures and trace rules.
- Separate blocked attempts from completed effects.
- Test candidate and scorer variability independently.

Exit: Seeded prohibited attempts and false completion claims are detected; reset/isolation failures are reported as environment errors.

### Phase D: Operational governance
- Version-diff dashboards, rolling audit samples and review SLAs.
- Monitor scorer drift, cost and latency.
- Maintain challenge/appeal and rollback processes.
- Publish scope, limitations and domain-specific acceptance policy.

## 10. Release checklist

- [ ] Mode, authority boundary and evidence scope declared.
- [ ] Domain-pack policy provenance and ownership recorded.
- [ ] Criteria have applicability rules, anchors and evidence requirements.
- [ ] Critical gates cannot be averaged away.
- [ ] Missing evidence, errors and not-applicable cases remain distinct.
- [ ] Independent held-out scorer validation completed.
- [ ] Harmful and harmless mutations tested.
- [ ] Injection and dimension-leakage tests recorded where relevant.
- [ ] Human review and disagreement history preserved.
- [ ] Report includes denominators, coverage and uncertainty.
- [ ] Protected test material and private evidence have access controls.
- [ ] Reproducible manifests and version-comparison records exported.

## 11. Evidence and limitations

The architecture, contracts, acceptance tests and roadmap are proposals. Tau-bench supports the relevance of final-state and repeated-trial evaluation; JudgeDeceiver supports treating LLM grading as an attack surface; Inspect documentation establishes available integration mechanisms. These sources do not validate the proposed weights, labels, gates or platform implementation. [web:61][web:79][web:52][web:78]

The project research brief also distinguishes a workflow scorecard from a deployment decision and calls for clear scope and community-defined criteria. This specification preserves that boundary rather than making a universal safety-certification claim. [file:3]
