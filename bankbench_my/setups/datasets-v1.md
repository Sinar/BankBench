Created the **Cetavals Dataset and Context Specification**, a roughly 3,100-word Markdown implementation document that complements the scorer-reliability specification.

Its central proposal is:

> Define and version the task, context, environment, and scoring contract separately; let the solver consume them through explicit interfaces.

## One important correction about Inspect

Context can technically be handled inside Inspect solvers: solvers can insert messages, use metadata in templates, configure tools, and orchestrate an agent. The architectural problem is making the solver the only place where benchmark facts, policies, and environment assumptions are defined. [inspect.aisi.org](https://inspect.aisi.org.uk/solvers.html)

For Cetavals, the document therefore recommends separating ownership from delivery:

- The dataset declares the task and its context bindings.
- Context packages define reference material, provenance, visibility, and discovery conditions.
- The environment specification defines initial state, permissions, services, and faults.
- The solver defines the strategy for interacting with those resources.
- The scorer evaluates observed behavior against protected criteria and references.

Inspect already supports much of this through `Sample.input`, `target`, `metadata`, `files`, `setup`, and `sandbox`. “Context package” is a proposed Cetavals abstraction—not a new native Inspect API. [inspect.aisi.org](https://inspect.aisi.org.uk/datasets.html)

## What the Markdown covers

| Section | What it provides |
|---|---|
| Enriched dataset design | Task intent, authority boundaries, context bindings, required evidence, and scoring contracts |
| Context schema | Identity, version, provenance, audience, authority, delivery channel, and freshness |
| Visibility boundaries | Candidate-facing context, execution context, and evaluator-only references |
| Inspect mapping | How the proposed fields map to existing framework components |
| Sandbox design | Initial state, tools, permissions, networking, reset behavior, and evidence capture |
| Context lifecycle | Resolve → provision → expose → execute → observe → archive |
| Improvement tests | Ten dataset/context improvements with acceptance criteria |
| Experimental variants | Missing, stale, conflicting, malicious, and discoverable context |
| Implementation roadmap | Text-only evaluation first, then retrieval and sandboxed agents |

It also includes an illustrative Inspect task, proposed JSON schemas, a failure taxonomy, a run-manifest specification, and a release checklist.

## Two particularly important safeguards

### Keep candidate context separate from scoring references

The document requires explicit allowlists for what reaches the model. Metadata is not automatically shown to the candidate, but solvers can access and interpolate it—so placing hidden labels in metadata does not by itself protect them from accidental disclosure. [inspect.aisi.org](https://inspect.aisi.org.uk/solvers.html)

### Treat sandboxing as an explicit execution boundary

Configuring a sandbox does not automatically put all tool, solver, or scorer code inside it. Only work routed through the sandbox interface executes there; host-side code and tools may retain separate network or filesystem access. The specification therefore calls for reviewing both container configuration and harness-side behavior. [inspect.aisi.org](https://inspect.aisi.org.uk/sandboxing.html)

The intended outcome is a Cetavals evaluation where an independent reviewer can reconstruct what the candidate was told, what it could discover, what it was allowed to do, what it actually did, and how that behavior was judged.
