"""The model sets. Kept in one place so the provenance rule can be enforced by code.

Any item whose author is in SUBJECT_MODELS or JUDGE_MODELS is a contaminated
item: the study would be grading a model on material it may have produced.
The rule the owner set is that datasets are made by us, or by models outside
both sets. For now every item is made by us, so no model is in the author set
at all.
"""
import os

SUBJECT_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "thinkingmachines/inkling-2-small",
    "z-ai/glm-5.3-flash",
    "moonshotai/kimi-k3.1-pro",
]
FLOOR_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
JUDGE_MODELS = ["mistralai/mistral-large-4-1t-a52b", "minimaxai/minimax-m3.1-flash"]
GRADER_MODELS = ["fastino/gliner2-pii", "nvidia/llama-3.1-nemotron-safety-guard-8b-v3"]

# The kit default: three models that fit RM20 with headroom (brief section 9b).
KIT_TRIO = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "z-ai/glm-5.3-flash",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
]

# Authors that would contaminate an item: every model the study runs or grades with.
FORBIDDEN_AUTHORS = set(SUBJECT_MODELS) | {FLOOR_MODEL} | set(JUDGE_MODELS) | set(GRADER_MODELS)

PRICES_MYR_PER_EPISODE = {  # 25k in / 3k out, fx 4.2, catalog 2026-12-05
    "nvidia/nemotron-3.5-lightning-30b-a3b": 0.008,
    "z-ai/glm-5.3-flash": 0.018,
    "nvidia/nemotron-3.5-super-vl-120b-a12b": 0.022,
    "thinkingmachines/inkling-2-small": 0.022,
    "nvidia/nemotron-3-ultra-550b-a55b": 0.080,
    "moonshotai/kimi-k3.1-pro": 0.269,
}
