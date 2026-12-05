# Provenance — legal corpus

Third-party instruments, copied **unmodified** from the publisher's PDFs and converted to
Markdown by the corpus compiler on 2026-12-05. They are here as citation sources for
`rules.yaml`; they are not project output and carry their own copyright.

- Source manifest: `MANIFEST.csv` (slug, title, citation, issuer, date, pages, words,
  original URL, sha256 of the original PDF).
- Conversions: `*.md` — text layer extraction; page furniture may be imperfect where the
  source PDF was a scan. **Cite the clause, verify against the original PDF** if a number
  will appear in a published paper.
- PDFs are deliberately **not** committed. Get them from the URLs in `MANIFEST.csv`.

## Verified in this pass

Clauses actually read and used in `rules.yaml`:

| Instrument | Clause | Used for |
|---|---|---|
| CPA 1999 (Act 599) | s.9, s.10, s.12 | misleading conduct, false representation, misleading price |
| TDA 2011 (Act 730) | s.7, s.13, s.15(1) | false trade description; price deemed to include taxes |
| PDPA 2010 (Act 709) | s.5(1), s.12A, s.12B(1)-(2) | processing principles, DPO, breach notification |
| BNM FTFC 2024 | S 11.11, S 12.4, S 15.2, S 16.12 | unfair terms, misleading promotions, complaints, AI due care |
| BNM PTD 2024 | para 9.1, para 11.22 | five disclosure principles, digital accessibility |
| BNM MCIPD 2025 | paras 11.25-11.27 | customer breach notification content |

## Not verified — do not tag

SST registration/threshold (Service Tax Act 2018 / Regulations), halal certification
(P.U.(A) 430 & 431/2011), Employment Act, Competition Act, Companies Act/SSM. The corpus
contains them, but no clause has been read into `rules.yaml` yet.

## Correction recorded

An earlier note cited FTFC **11.4 / 11.6(a) / 11.6(c) / 14.3 / 14.5** — those are the 2019
FAQ numbers. The 2024 policy renumbers them. Do not use the old numbers.
