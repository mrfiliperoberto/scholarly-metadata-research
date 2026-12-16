# DOI Metadata Quality Audit: A Comparative Assessment of OpenAlex and Crossref

**Question.** How complete and consistent are selected bibliographic metadata fields across OpenAlex and Crossref for the same DOI records?

**Sources.** OpenAlex API and Crossref REST API, retrieved 2026-12-16. Independent analysis, not endorsed by OpenAlex, Crossref, the University of Ottawa or the ScholCommLab.

## Summary of findings (see [reports/RESULTS.md](reports/RESULTS.md))
- 100 DOIs (stratified sample of the Project 1 corpus). 93 were found in both sources. The other 7 are DataCite DOIs (Zenodo, OSF, arXiv, …), which are expected to be absent from Crossref.
- High agreement on title (97.8%), type (98.9%, via crosswalk), number of authors (96.7%) and ISSN overlap (100%).
- Dates differ in 12% of records. In every case OpenAlex has the earlier date (earliest electronic date vs Crossref's print-only `issued`).
- Low agreement on publisher (51%) and on strict ORCID sets (44%). These are differences of definition: host organisation vs depositing member, and disambiguation-derived ORCIDs vs deposited ORCIDs. In 51 of 54 records, every Crossref ORCID is also in OpenAlex.
- Crossref sometimes lists organisations or affiliations as authors.

## How to run
```
python -m cr_audit.pipeline synthetic   # offline demo on shared/synthetic_fixtures/doi_pairs.json
python -m cr_audit.pipeline sample      # needs Project 1 processed works.csv
python -m cr_audit.pipeline fetch       # ~100 OpenAlex (free) + ~110 Crossref requests, cached
python -m cr_audit.pipeline compare
```
Settings: [config/audit.toml](config/audit.toml). An optional polite-pool e-mail is read only from the `CROSSREF_MAILTO` environment variable, which is unset by default.

## Contents
| Path | Content |
|---|---|
| `src/cr_audit/sample.py` | stratified, seeded, order-independent sampling |
| `src/cr_audit/sources.py` | Crossref and OpenAlex DOI clients, whitelists (no abstracts), cache |
| `src/cr_audit/compare.py` | normalisation and per-field comparison rules |
| `src/cr_audit/metrics.py` | coverage, completeness and agreement with explicit denominators |
| `src/cr_audit/pipeline.py` | CLI and figures |
| `tests/` | offline unit tests |
| `notebooks/` | thin notebook calling `src/` |
| `reports/RESULTS.md` | narrative results and divergence report |

Methodology: [../../RESEARCH_METHODOLOGY.md](../../RESEARCH_METHODOLOGY.md). Decisions: [../../docs/DECISIONS.md](../../docs/DECISIONS.md).
