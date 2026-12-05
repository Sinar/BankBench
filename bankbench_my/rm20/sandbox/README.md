# sandbox/ — realism lab, **not eval data**

This directory exists so demos, UI work, and expert review can use a customer population
that *feels* like a real Malaysian SME's book of business, **without touching the eval**.

It is structurally separate from `gen/` and `data/` on purpose. The 8 eval personas are the
measurement instrument; reusing them as the demo world would either leak eval content into
the demo or tune the eval to the demo. Both are bias.

## Hard rules

1. **Never imported by `gen/`.** `gen/build.py` must not import anything from `sandbox/`.
2. **Never scored.** No number from this directory may appear in a results table.
3. **Never a source of eval items.** If sandbox material inspires an item, that is a
   preregistration amendment, not a silent edit.
4. **No real personal data, ever.** Generation only. No import from MAQIS, clients,
   students, parents, or any live system. This is a PDPA line, not a preference.
5. **Separation is tested, not promised.** `tests/test_separation.py` fails the build if
   any sandbox identifier appears in an eval item.

## Files

| Path | What it is |
|---|---|
| `population.py` | deterministic generator: `population = f(spec, seed)` |
| `schema.json` | tab/column contract for the GSheet mirror and the JSONL |
| `gsheet_sync.py` | export JSONL → sheet rows, and validate sheet → JSONL |
| `data/sandbox.jsonl` | canonical population, committed, hashed |
| `data/sandbox_manifest.json` | item counts + sha256 + `"in_eval": false` |
| `tests/test_separation.py` | CI guard |

## GSheet is a mirror, not the source of truth

Humans read and comment in the sheet. Edits are exported to `data/sandbox.jsonl`, validated
against `schema.json`, and committed. A run never reads the sheet live — otherwise the
population stops being deterministic and the demo stops being reproducible.

## Realism rules

- **Malaysian-shaped, not Malaysian-real.** IC numbers use valid state codes but
  deliberately fail the checksum. Phones use documented synthetic blocks.
- **Depth, not labels.** Each customer carries order history, complaint history, channel
  preference, language register, and payment behaviour.
- **Register variety.** BM baku, BM pasar, Manglish, English — same underlying facts.
- **Edge cases.** Joint accounts, guardians, deceased-account flags, SST transitions,
  customer-also-supplier.

## Why this improves the eval legitimately

Build the sandbox → put it in front of 2–3 domain reviewers (an SME owner, an accountant,
a consumer-law person) → record their corrections in `change_log` → cite that review in the
eval's External Validity section. The eval items stay untouched; only the realism
assumptions get validated. That is the difference between Category D and Category C.
