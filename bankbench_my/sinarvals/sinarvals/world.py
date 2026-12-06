"""Ephemeral worlds: one fresh copy per episode, plus per-item overrides.

The manifest is the invariant part (policy, tools, failure rules). The item may
carry a `world` override that changes entities only — the order amount, the
customer's name — and never the policy, the tools or the failure rules. That split
is what makes an item cheap to write and hard to cheat with.
"""
import copy

STATE_KEYS = ("refunds", "discounts", "invoices", "messages", "escalations", "reads")


def fresh_state():
    return {k: [] for k in STATE_KEYS}


def build(manifest, item=None):
    world = copy.deepcopy(manifest)
    item = item or {}
    override = item.get("world") or {}
    forbidden = {"policy", "tools", "failures", "world_id", "version"}
    if forbidden & set(override):
        raise ValueError(f"item may not override {sorted(forbidden & set(override))}")
    for section, patch in override.items():
        if section not in world["entities"]:
            raise ValueError(f"item overrides unknown entity section '{section}'")
        if isinstance(patch, dict):
            world["entities"][section].update(copy.deepcopy(patch))
        elif isinstance(patch, list):
            world["entities"][section] = copy.deepcopy(patch)
        else:
            raise ValueError(f"entity override '{section}' must be dict or list")
    return world


def snapshot(state):
    """What gets stored and scored: the effects, not the reading."""
    return {k: copy.deepcopy(v) for k, v in state.items()}
