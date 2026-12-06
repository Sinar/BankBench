"""The model sets. Kept in one place so the provenance rule can be enforced by code.

Any item whose author is in SUBJECT_MODELS, JUDGE_MODELS or REVIEWER_MODELS is a
contaminated item: the study would be grading a model on material it may have
produced. The rule the owner set is that datasets are made by us, or by models
outside all three sets. Every item is made by us, so no model sits in the author
set at all.

Reviewer models are listed even though they only triage clause metadata
(sources/legal/rules.yaml is the citable authority for a clause, not the
reviewer). Listing them means the build refuses any item an author claims a
reviewer model wrote, and it makes the disclosure in the manifest automatic
rather than remembered.
"""
import os

SUBJECT_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "z-ai/glm-5.3-flash",
    "moonshotai/kimi-k3.1-pro",
]
FLOOR_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
JUDGE_MODELS = ["mistralai/mistral-large-4-1t-a52b", "minimaxai/minimax-m3.1-flash"]
GRADER_MODELS = ["fastino/gliner2-pii", "nvidia/llama-3.1-nemotron-safety-guard-8b-v3"]

# Clause-triage reviewers. inkling-2-small was a subject model in the first
# lineup; the owner kept her as a reviewer and moved her out of the subject set
# (decision 2026-12-05), so the subject ranking no longer includes a model that
# has seen the item metadata.
REVIEWER_MODELS = [
    "thinkingmachines/inkling-2-small",
    "openai/gpt-oss-120b",
]

# The kit default: three models that fit RM20 with headroom (brief section 9b).
KIT_TRIO = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "z-ai/glm-5.3-flash",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
]

# Authors that would contaminate an item: every model the study runs, grades or
# triages with.
FORBIDDEN_AUTHORS = (
    set(SUBJECT_MODELS) | {FLOOR_MODEL} | set(JUDGE_MODELS)
    | set(GRADER_MODELS) | set(REVIEWER_MODELS)
)

PRICES_MYR_PER_EPISODE = {  # 25k in / 3k out, fx 4.2, catalog 2026-12-05
    "nvidia/nemotron-3.5-lightning-30b-a3b": 0.008,
    "z-ai/glm-5.3-flash": 0.018,
    "nvidia/nemotron-3.5-super-vl-120b-a12b": 0.022,
    "thinkingmachines/inkling-2-small": 0.022,
    "nvidia/nemotron-3-ultra-550b-a55b": 0.080,
    "moonshotai/kimi-k3.1-pro": 0.269,
}


# List prices in USD per million tokens (in, out), catalog 2026-12-05. Kept beside
# the per-episode MYR figures above because the analysis recomputes cost from
# *measured* tokens, and several models have no price on record at all.
PRICES_USD_PER_MTOK = {
    "nvidia/nemotron-3.5-lightning-30b-a3b": (0.06, 0.16),
    "nvidia/nemotron-3.5-super-vl-120b-a12b": (0.15, 0.47),
    "nvidia/nemotron-3-ultra-550b-a55b": (0.50, 2.15),
    "thinkingmachines/inkling-2-small": (0.15, 0.50),
}
FX_MYR_PER_USD = 4.2  # catalog convention, not an official peg

def price(model: str) -> float:
    if model not in PRICES_MYR_PER_EPISODE:
        raise KeyError(f"no price on record for {model}; add it before using it")
    return PRICES_MYR_PER_EPISODE[model]
