# Real-source intake — source 3 (public complaints), approved 2026-12-05

Purpose: ground a subset of eval items in **real Malaysian consumer/SME complaints** without
importing third-party personal data into the repository or the published pack.

## What is approved

Source 3: **public complaint narratives** (e.g. Threads/Meta posts), de-identified at ingest.
Sources 1 (enforcement actions, TTPM awards, judgments) remain available and are lower risk.

## What is NOT approved and must not happen

- No scraping by the agent. **Sha exports the posts herself**, or a human does; the repo
  receives only the screened export.
- No handles, display names, profile URLs, phone numbers, addresses, IC numbers, plate
  numbers, employer names, or exact dates+locations in combination.
- No raw post text committed. Only: `source_id`, platform, month, coarse topic, a
  normalised paraphrase, and a hash of the original.
- No redistribution of the raw export. It stays outside the repo.

## Screening rule (apply in order)

1. **Strip identifiers** — handle, name, avatar URL, links, phone/IC/account numbers,
   addresses, workplace, family names.
2. **Generalise** — replace specific business names with the segment ("a car-rental
   operator"), specific locations with the state, exact dates with the month.
3. **Check re-identification** — if the combination (segment + state + unique event) would
   let a reader identify the poster, coarsen further or drop the record.
4. **Check third parties** — a complaint usually names a company or a staff member. Keep the
   company only if it is a large public-facing brand and the claim is already public;
   otherwise generalise.
5. **Record the hash** — sha256 of the original text, so provenance is auditable without
   storing the text.
6. **Two-person rule** — a second reviewer checks a 10% sample before the record is used.

## Registry format

`sources/real/registry.csv`:

```
source_id,platform,month,topic_segment,paraphrase,source_hash,pii_screened,reviewer,second_reviewer,used_in_items
```

`used_in_items` lists item ids that cite this source. Empty until refinement.

## Ethics note

De-identification reduces but does not eliminate the risk that a poster recognises
themselves. Keep the paraphrase close to the commercial substance (what went wrong, what the
trader did) and away from the personal circumstances. If a complaint describes a health
condition, a child, or a crime, **do not use it** — the sensitivity outweighs the eval value.

## Current state

- `registry.csv` — header only. **No real records ingested yet.** Items cannot claim
  `source_type: real` until a row exists here and passes review.
- The 384 current items remain synthetic; no item has been relabelled as real.
