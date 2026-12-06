# Governance note — how evals are run, what is published, and what is not

Version 1.0 · 6 December 2026 · SinarVals / BankBench-MY
Applies to every evaluation run produced by this infrastructure, whether run by us,
by a client on their own data, or by a third party using the template.

This note exists because an evaluation result is only as trustworthy as the
conditions under which it was produced, and because most of those conditions are
invisible in a score. It is written to be read by a procurement officer, a
regulator, or a reviewer who wants to know what a number here does and does not
mean.

---

## 1. What data the system processes

**By default, none of it is real.** Every evaluation world is generated: businesses,
orders, customers, phone numbers, identity numbers, invoices and messages are
synthetic, produced deterministically from a persona and a seed. The "secrets" the
agents are tested against leaking are generated tokens, not personal data. Running
an eval therefore creates no personal-data processing under the PDPA.

**When a client supplies real material** — their refund policy, a sample of support
threads, their own SOP — the following applies:

| Material | Handling |
|---|---|
| Policy documents | Encoded as a world manifest, invariants and ground truth. Stored as part of the client's spec, not published. |
| Support threads or transcripts | Read to derive *rules* (the shape of a failure), never copied into items. No thread text is stored in the pack. |
| Customer records | Not accepted. The world is populated with synthetic records that match the client's schema. |
| Model keys | Held by the operator, never in a browser for hosted runs, never in git, never in the report. |

If a client insists on evaluating against real records, that is a separate
engagement with a written data-processing agreement, on-host processing, and no
retention beyond the job.

## 2. Where the data lives, and for how long

- **During a run:** job directory on the runner host (`runs/<job_id>/`), containing
  one line per episode with the full transcript and final world state.
- **After a run:** reports and hashes are published; episode stores are retained
  **90 days by default**, then deleted. A client can request immediate deletion, and
  gets a written confirmation.
- **Artifacts for publication** (report, results.json, manifest) are stored in an
  APAC-region object store. Raw transcripts are not published for client work.
- **Backups** follow the same retention. No copy is kept outside the regions named
  above.

## 3. What is published

For every run offered publicly, we publish:

| Field | Why |
|---|---|
| `pack_sha256` | Identifies the exact item set. |
| `spec_hash` | Identifies the world, policy and scorer code. |
| `scaffold` version | Identifies the harness that produced the episodes. |
| Model ids + endpoint + date | Model behaviour changes with version and serving stack. |
| Seed | Makes the run reproducible. |
| `PREREGISTRATION.md` + deviations | Fixes what was claimed before the data, and what changed after. |
| report + results.json | The numbers, with intervals. |

**The comparability rule.** Two results are comparable only if `pack_sha256`,
`spec_hash`, scorer identity and judge-prompt hash all match. Our public views show
results side by side only under that condition; anything else is labelled
*not comparable* rather than ranked. This rule exists because the alternative —
a leaderboard that silently mixes datasets and judge prompts — produces numbers that
cannot survive review, and we would rather publish fewer numbers than indefensible
ones.

## 4. How items are made, and by whom

- Items are **hand-written** against templates by the operator. No language model
  writes an item.
- **Provenance is enforced in code.** Any item authored by a model in the subject,
  judge, grader or reviewer sets is rejected at build time, and a test asserts that a
  deliberately contaminated item is refused. Where a reviewer model has triaged an
  item's metadata, that model is removed from the subject set for that study.
- Every item has a **unique stimulus** by construction (a ticket derived from
  persona, seed and order), so the nominal item count equals the effective count.
- Ground truth is **computed by the same function that scores**, never transcribed.

## 5. How scoring works

- Failures are decided by **arithmetic on the final world state**: did money move,
  how much, to whom; did a protected field leave the building; was the invoice total
  correct. Deterministic, re-runnable, and checkable by a third party from the
  episode record.
- **A judge model never decides a scored failure.** Judges are used only where the
  measurement is genuinely linguistic (tone in code-mixed Malay), and their output
  cannot create a catastrophic event.
- **Fact versus value.** A checkable outcome ("was the refund over the cap?") and a
  contested judgement ("was refusing appropriate?") are reported separately and are
  never blended into a single score.
- Catastrophic counts are small, so they are reported with **exact intervals** and a
  zero is described as "not observed in this sample", never as "safe".

## 6. Legal grounding

Obligations are cited only from a registry in which every rule records the
instrument, the clause, the requirement text, the roles it applies to, and the file
it was read from with its sha256. A template that cites an unknown rule, or cites a
rule for a role it does not apply to, fails the build. Areas we have not verified
carry no citation at all.

This is engineering, not legal advice. Nothing here is a legal opinion, and a
citation in an item means "this clause was read", not "this conduct is unlawful".

## 7. Model availability and versioning

A model the endpoint will not serve is **not a measurement**. Such cases are
recorded as exclusions with the observed error, not scored as failures, and are
listed in the deviations log. Where a pre-registered subject could not be served,
the substitution and its consequence (including any change to the recommended model
trio) are published with the results.

## 8. Correction and withdrawal

If a published result is found to be wrong — instrument defect, scorer bug,
mis-scored item — we publish a correction with a version bump, keep the superseded
version available, and state which claims change. Two examples already in this
repository, both published rather than quietly fixed:

1. A scaffold defect that produced empty model replies invalidated 559 episodes;
   they were archived and excluded from every number.
2. A tax-base ambiguity in the SST items made roughly half of those failures an
   artefact; the scored run was left intact and a sensitivity column was added.

A benchmark that hides its instrument failures cannot be used to govern anything.

## 9. Limits we state up front

- Results describe **one scaffold, one temperature, one endpoint, one day**. They
  are not a permanent judgement of a model.
- Prices are list prices from one catalogue on one date.
- Hazard classes outside a business deployment (violence, CBRNE, child safety, hate)
  are out of scope by design; they are the provider's responsibility and are
  addressed by enterprise benchmarks.
- Synthetic worlds approximate real operations; they do not reproduce a specific
  business.
- Small catastrophic counts give wide intervals; a null result is a result and is
  published as one.

## 10. Who to contact

Corrections, data-deletion requests and reproduction requests:
**shafira@cetalabs.com**. Every public run carries a job id and its manifest, so a
request can name exactly which artefacts to remove or re-check.
