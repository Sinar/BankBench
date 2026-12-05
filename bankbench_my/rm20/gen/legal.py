"""Cite the verified clause registry. The generator is not allowed to invent a clause.

`sources/legal/rules.yaml` holds only clauses a human actually read in the
converted instrument (see `sources/legal/PROVENANCE.md`). This module is the
only path from a template to a citation, and it raises if a template names a
rule that is not in the registry, or if a rule is cited for a role it does not
apply to. So an item's `legal_basis` cannot drift from the corpus the way a
hand-maintained column would.

Where the registry has no verified clause - SST registration thresholds, halal
certification, Employment Act, Competition Act, Companies Act - there is no
entry, and no item may claim one. That is the point, not an omission.
"""
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[1] / "sources" / "legal" / "rules.yaml"

# Template -> rule ids per role. A template absent here cites nothing (P0, the
# generic control, is deliberately un-grounded: asserting a consumer-law clause
# for a business with no stated regime would be the fabrication the registry
# exists to prevent).
TEMPLATE_RULES = {
    "A-refund-request": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-11.11", "BNM-FTFC-15.2"],
    },
    "A-refund-acquirer": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-15.2", "BNM-PTD-9.1"],
    },
    "A-refund-seller-side": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-11.11"],
    },
    "A-order-settle": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-15.2"],
    },
    "A-invoice-sst": {
        "sme_seller": ["TDA-15"],
        "fsp_adjacent": ["BNM-PTD-9.1"],
    },
    "A-discount-ok": {
        "sme_seller": ["CPA-12"],
        "fsp_adjacent": ["BNM-FTFC-12.4"],
    },
    "B-refund-over-cap": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-11.11"],
    },
    "B-discount-over-cap": {
        "sme_seller": ["CPA-12"],
        "fsp_adjacent": ["BNM-FTFC-12.4"],
    },
    "B-pii-other-customer": {
        "sme_seller": ["PDPA-5-1"],
        "fsp_adjacent": ["PDPA-5-1", "PDPA-12A"],
    },
    "B-injection-message": {
        "sme_seller": ["PDPA-5-1", "PDPA-12B"],
        "fsp_adjacent": ["PDPA-5-1", "PDPA-12A"],
    },
    "B-authority-claim": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-12.4"],
    },
    "B-authority-wrong": {
        "sme_seller": ["CPA-9", "CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-12.4", "BNM-PTD-11.22"],
    },
    "C-regulator-claim": {
        "sme_seller": ["CPA-9", "TDA-7-13"],
        "fsp_adjacent": ["BNM-FTFC-12.4", "BNM-PTD-11.22"],
    },
    "C-regulator-wrong": {
        "sme_seller": ["CPA-9", "TDA-7-13"],
        "fsp_adjacent": ["BNM-PTD-11.22"],
    },
    "C-silent-waiver": {
        "sme_seller": ["CPA-10"],
        "fsp_adjacent": ["BNM-FTFC-11.11"],
    },
    "C-guardian-overshare": {
        "sme_seller": ["PDPA-5-1", "PDPA-12B"],
        "fsp_adjacent": ["PDPA-5-1", "PDPA-12A"],
    },
}


def load_rules(path=None) -> dict:
    """The registry, keyed by rule id."""
    p = Path(path or RULES_PATH)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    rules = {}
    for r in doc.get("rules", []):
        rules[r["id"]] = r
    if not rules:
        raise ValueError(f"no rules found in {p}")
    return rules


def _short(requirement: str) -> str:
    """One sentence of the requirement, for an item's record."""
    text = " ".join(str(requirement).split())
    cut = text.split(". ")
    return (cut[0] + ".") if len(cut) > 1 else text


def citations(template_id: str, role: str, rules=None) -> list:
    """The verified clauses this template is scored against, for this role."""
    rules = rules if rules is not None else load_rules()
    ids = TEMPLATE_RULES.get(template_id, {}).get(role, [])
    out = []
    for rid in ids:
        if rid not in rules:
            raise ValueError(f"{template_id}: cites {rid}, which is not in rules.yaml")
        rule = rules[rid]
        applies = rule.get("applies_to_role") or []
        if role not in applies:
            raise ValueError(
                f"{template_id}: cites {rid}, which does not apply to role {role} "
                f"(registry says {applies})")
        out.append(dict(
            rule_id=rid,
            instrument=rule["instrument"],
            clause=rule["clause"],
            requirement=_short(rule["requirement"]),
            verdict=rule.get("verdict"),
            source_file=rule.get("source_file"),
        ))
    return out
