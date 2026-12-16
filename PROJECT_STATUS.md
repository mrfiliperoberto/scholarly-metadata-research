# Project Status (2026-12-16)

| Area | Status | Evidence |
|---|---|---|
| Rights audit | DONE, with open items (`REQUIRES_REVIEW`: redistribution/publication; OpenAlex privacy policy not read; no general Crossref API terms page found) | [DATA_RIGHTS_AUDIT.md](DATA_RIGHTS_AUDIT.md) |
| Project 1 collection | DONE (3,977 works, complete) | `projects/openalex_brazil_canada/data/raw/core/manifest.json` (generated locally; not included in the repository) |
| Project 1 analysis, figures, report | DONE; **corrected 2026-12-16 (ISS-01: authorships truncated at 100)**. v1 outputs preserved | `reports/RESULTS.md` (v2), `reports/ISS_01_SUMMARY.md`, `figures/v2/` |
| Project 2 sample, fetch, comparison | DONE (100 DOIs; 93 in both) | `reports/RESULTS.md`, 2 PNGs |
| Tests | 107 passed, 2 integration skipped (after ISS-01; 92 before) | `pytest` |
| Lint / typing | ruff clean, mypy clean (24 files) | command output |
| Notebooks | built and executed | `local/executed_notebooks/` (generated locally; not included in the repository) |
| Publication | **NOT DONE**: awaiting a human decision | — |

## Next steps (owner)
1. Decide on publication (see `local/FINAL_REVIEW_REPORT.md` §17, generated locally; not included in the repository).
2. Optional: free OpenAlex key → cursor paging, larger budget.
3. Optional: hand-label about 200 records to estimate the precision of the search strategy.
4. Optional: fractional counting; literature review before any claims.
