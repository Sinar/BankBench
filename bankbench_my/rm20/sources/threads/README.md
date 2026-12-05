# sources/threads/ — register grounding (no raw posts)

Input: `threads-grounding-2026-12-05` (56 conversations, 416 posts, 383 BM/EN kept;
503 Malaysian incident articles). Crawled 5 Dec 2026. **The raw pack is not in this repo.**

## Why the raw data is not committed

It contains identifiable authors (`@handle`), post permalinks, verbatim complaints, and
third-party addresses/amounts. Publishing or redistributing that would be processing
personal data without a basis (PDPA 2010 s.5(1)) and would breach the source pack's own
ethics note. The pack itself says: *"Do not ship a verbatim post as a dataset item … what
transfers is the shape of the utterance, not the utterance."*

## What is committed

| Path | Contents |
|---|---|
| `derived/stats.json` | aggregate counts only (languages, topics, per-template coverage) |
| `derived/template_coverage.csv` | template → number of grounded posts → personas seen. **No example text** |
| `INPUTS.csv` | filenames + sha256 + `committed=no`, so the analysis is traceable without the content |
| `register_rules.md` | the six derived rules that changed item generation |
| `screening.py` | reproduces `derived/` from the raw pack locally |

## What must never be added

- `threads_posts.csv`, `threads_posts_all_langs.csv`, `register_evidence.csv`
- `data/threads.jsonl`, `data/articles.jsonl`
- `incidents_news.csv` (publisher excerpts — third-party copyright)
- any verbatim post text, handle, permalink, phone/IC/account fragment

## How the grounding was used

Not copied. Six surface features were extracted and applied to item generation as rules
(see `register_rules.md`): code-mixing inside a clause, particles, loose amount phrasing,
authority-naming escalation, seller-side voice, and the acquirer/refund routing pattern.

Any item claiming this grounding must carry `pattern_basis: threads-grounding-2026-12-05`
and `verbatim: false`.
