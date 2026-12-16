# Open Science Research Landscape: A Comparative Analysis of Brazil and Canada (2015–2025)

**Question.** How has scholarly production related to open science evolved in Brazil and Canada between 2015 and 2025, considering the institutional affiliations of the works?

Operationally, the corpus consists of works retrieved by open-science search terms in titles and abstracts; it measures output matching these terms, not all open-science research (precision not yet validated; see Limitations).

**Source.** OpenAlex API, queried 2026-12-16. Independent analysis, not endorsed by OpenAlex, the University of Ottawa or the ScholCommLab.

## Summary of findings (descriptive; see [reports/RESULTS.md](reports/RESULTS.md))
- The core search (umbrella phrases in EN/PT/ES/FR, title or abstract) returns **3,977 unique works**: Brazil 2,150, Canada 1,912, co-affiliated 85 (full counting; corrected version, see below).
- Both countries grew steadily from 2015 to 2025. Relative to each country's total OpenAlex output, Canada is higher in every year (2.6 → 21.3 per 10,000 works) than Brazil (1.1 → 19.1).
- Search language matters: an English-only strategy loses 32% of Brazilian works but only 2% of Canadian works.
- Open-access profiles differ (diamond 38.7% BR vs 6.6% CA; gold 18.5% vs 33.6%). These differences mirror each country's overall publishing system.
- Brazil–Canada co-affiliation is rare (2% of unique works).

**Correction (ISS-01, 2026-12-16).** OpenAlex list responses show only the first 100 authorships of a work. The first version classified countries from them and misclassified 4 works (Canada 1,908 → 1,912; co-affiliated 81 → 85). The corrected version completes the 19 truncated works from the single-work endpoint. First-version outputs are preserved; changes are summarised in [reports/ISS_01_SUMMARY.md](reports/ISS_01_SUMMARY.md).

## How to run
From the repository root, with the virtual environment installed:
```
python -m oa_bc.pipeline synthetic   # offline demo on synthetic data (watermarked figures)
python -m oa_bc.pipeline collect     # record-level collection (resumable; uses the API budget)
python -m oa_bc.pipeline counts      # sensitivity strategies and national baselines
python -m oa_bc.pipeline recover     # ISS-01: truncation flags + complete authorship lists
python -m oa_bc.pipeline process     # corrected tables -> data/processed_v2/
python -m oa_bc.pipeline analyze     # -> reports/generated/tables_v2/, figures/v2/
```
All query parameters are in [config/study.toml](config/study.toml).

## Contents
| Path | Content |
|---|---|
| `config/study.toml` | API settings, scope, search strategies, `select` fields |
| `src/oa_bc/` | `client.py` (paging, retries, budget guard, checkpoint), `schema.py` (whitelist), `recovery.py` (ISS-01 complete authorship lists), `process.py` (country classification, dedup, quality), `analysis.py` (aggregations), `figures.py`, `pipeline.py` (CLI), `synthetic.py` |
| `tests/` | offline unit tests |
| `notebooks/` | thin notebook calling `src/` (executed copy in `local/`) |
| `reports/RESULTS.md` | narrative results, corrected version (real data, local review) |
| `reports/ISS_01_SUMMARY.md` | first version vs corrected version (aggregate summary) |
| `reports/archive/RESULTS_v1.md` | first-version results, preserved |
| `reports/generated/` | generated tables (git-ignored) |
| `figures/v2/` | corrected PNG figures (aggregate; included in the repository); `figures/*.png` = first version (generated locally; not included in the repository) |
| `data/raw`, `data/processed` (v1), `data/processed_v2`, `data/synthetic` | git-ignored |
| [DATA_RIGHTS_AUDIT.md](DATA_RIGHTS_AUDIT.md) | project-level rights summary |

Methodology: [../../RESEARCH_METHODOLOGY.md](../../RESEARCH_METHODOLOGY.md). Limitations: [../../docs/LIMITATIONS.md](../../docs/LIMITATIONS.md).

**Citation of data source.** Priem, J., Piwowar, H., & Orr, R. (2022). OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts. arXiv:2205.01833.
