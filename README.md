# Scholarly Metadata Research

> **Status: work in progress (v0.1, December 2026).** Results are
> preliminary: the search strategy's precision has not yet been
> validated (see Limitations). Independent project; not affiliated with
> or endorsed by OpenAlex, Crossref, the University of Ottawa or the
> ScholCommLab.

Two small, reproducible studies of scholarly metadata built on open bibliographic sources:

| Project | Question | Sources |
|---|---|---|
| [Open Science Research Landscape: Brazil and Canada (2015–2025)](projects/openalex_brazil_canada/README.md) | How has output retrieved by open-science search terms evolved in Brazil and Canada between 2015 and 2025, by institutional affiliation? | OpenAlex |
| [DOI Metadata Quality Audit](projects/crossref_metadata_audit/README.md) | How complete and consistent are selected bibliographic fields across OpenAlex and Crossref for the same DOIs? | OpenAlex, Crossref |

## At a glance (preliminary results)

**Project 1: Open-science-related output in Brazil and Canada (OpenAlex, 2015–2025)**
- 3,977 works matched open-science search terms (Brazil 2,150; Canada 1,912;
  85 co-affiliated with both).
- Relative to each country's total output, Canada is higher in every year
  (2025: 21.3 vs 19.1 per 10,000 works), although Brazil has more works in
  absolute terms since 2022.
- Search language matters: using only English terms would miss 32% of the
  Brazilian works but only 2% of the Canadian ones.
- Diamond open access accounts for 38.7% of Brazilian works vs 6.6% of
  Canadian works, mirroring each country's overall publishing system.

![Works per 10,000 national works, Brazil and Canada](projects/openalex_brazil_canada/figures/v2/p1_per_10k_national.png)

**Project 2: DOI metadata audit (OpenAlex vs Crossref, 100 DOIs)**
- 93 DOIs were found in both sources; the other 7 are DataCite DOIs, so their
  absence from Crossref is expected.
- Agreement is high for titles (97.8%), document types (98.9%) and ISSNs
  (100% overlap).
- Publisher agreement is low (51%) because the sources record different
  things (host organisation vs depositing member), not because either is
  wrong.
- ORCID sets are identical in only 44% of records, but in 51 of 54 records
  every Crossref ORCID also appears in OpenAlex.
- In all 11 date differences, OpenAlex gives the earlier date (likely online
  vs print publication; not yet verified record by record).

![Field agreement, OpenAlex vs Crossref](projects/crossref_metadata_audit/figures/p2_agreement.png)

**Start here:** [Project 1 results](projects/openalex_brazil_canada/reports/RESULTS.md)
· [Project 2 results](projects/crossref_metadata_audit/reports/RESULTS.md)
· [ISS-01: how a four-work count gap revealed truncated author lists](projects/openalex_brazil_canada/reports/ISS_01_SUMMARY.md)

> **Disclaimer.** This is independent portfolio work. It is not affiliated with, endorsed by or produced in collaboration with OpenAlex (OurResearch/Impactstory), Crossref, the University of Ottawa or the ScholCommLab. Results describe what the two databases contained on the query date (2026-12-16). They make no claims about research quality or causal effects.

## What the repository demonstrates
- API clients with timeouts, throttling, exponential backoff, `Retry-After` handling, budget guards, caching and resumable (checkpointed) collection.
- Explicit operational definitions: institutional country versus authorship country, full counting versus unique counting, and documented denominators.
- Data-rights handling. Abstract text is never stored: the pipeline never requests the abstract field from OpenAlex (searches match abstracts server-side), and Crossref responses are reduced to a field whitelist before anything is cached or written, with a guard that rejects any abstract key ([DATA_RIGHTS_AUDIT.md](DATA_RIGHTS_AUDIT.md)).
- A search strategy tested for sensitivity: language, field, breadth and geographic definition.
- 107 offline unit tests and 2 opt-in integration tests, with `ruff` and `mypy` clean.

## Layout
```
shared/scholarly_common/     HTTP, cache, checkpoint, DOI, I/O guard, logging, plotting
shared/synthetic_fixtures/   synthetic test fixtures (not real data)
projects/openalex_brazil_canada/   Project 1 (config/, src/oa_bc/, tests/, notebooks/, reports/, figures/, data/)
projects/crossref_metadata_audit/  Project 2 (config/, src/cr_audit/, tests/, notebooks/, reports/, figures/, data/)
docs/                        data dictionary, reproducibility, limitations, API reference, decisions
scripts/                     run_all.ps1, build_notebooks.py, workspace_audit.py
local/                       private run logs and the final review report (git-ignored)
```

## Quick start (Windows PowerShell; on POSIX shells use `.venv/bin/python`)
```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
.\.venv\Scripts\python.exe -m pytest                      # offline tests
.\scripts\run_all.ps1 -Synthetic                          # whole pipeline on synthetic data, no network
.\scripts\run_all.ps1                                     # real run (uses the APIs; see docs/REPRODUCIBILITY.md)
```

## Data and licensing
- **Code:** MIT (see [LICENSE](LICENSE)).
- **No record-level data is redistributed.** Raw API responses, caches, processed record-level tables and comparison files are git-ignored and are not part of this repository.
- **Published results and figures are aggregates** derived from:
  - **OpenAlex**, whose data OpenAlex declares to be CC0. Cite: Priem, J., Piwowar, H., & Orr, R. (2022). *OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts*. arXiv:2205.01833.
  - **Crossref** REST API: bibliographic metadata treated as facts. Abstracts returned in Crossref responses are dropped before anything is cached or written.
- **Reproduce** the record-level data and the aggregates locally with the scripts (`scripts/run_all.ps1`; see [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md)).
- See [DATA_RIGHTS_AUDIT.md](DATA_RIGHTS_AUDIT.md) for quotes, URLs and dates.

## How to cite the data sources
- Priem, J., Piwowar, H., & Orr, R. (2022). *OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts*. arXiv:2205.01833. https://arxiv.org/abs/2205.01833. Data from OpenAlex (openalex.org), CC0.
- Crossref REST API, https://api.crossref.org, documentation at https://www.crossref.org/documentation/retrieve-metadata/rest-api/.

## How this project was built
This is an independent learning project, developed with AI assistance.

- **My role:** I defined the research questions, scope and sources; wrote
  the instructions for each step; reviewed the reports, code and outputs;
  ran the pipeline and tests; inspected the figures; and asked for audits
  and corrections. I can explain the main modules and design decisions. I
  am still developing my Python skills.
- **AI assistance:** Claude Code (Anthropic), used in VS Code, wrote almost
  all of the code, the tests and the first drafts of the documentation. It
  also proposed most of the operational methodological choices (search
  terms, sampling design, comparison rules), which I reviewed and accepted,
  changed or rejected. A separate AI review session (Claude) checked
  methodology and licensing. It suggested that an unexplained count gap,
  already reported in the first version, could come from truncated author
  lists in OpenAlex API responses; this was confirmed and fixed (see the
  [ISS-01 summary](projects/openalex_brazil_canada/reports/ISS_01_SUMMARY.md)).
- **Responsibility:** I am responsible for the content, the interpretations
  and any errors, and for the decision to publish. AI tools are not authors
  of this work.

## Documentation map
[RESEARCH_METHODOLOGY.md](RESEARCH_METHODOLOGY.md) · [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) · [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) · [docs/LIMITATIONS.md](docs/LIMITATIONS.md) · [docs/API_REFERENCE.md](docs/API_REFERENCE.md) · [docs/DECISIONS.md](docs/DECISIONS.md) · [PROJECT_STATUS.md](PROJECT_STATUS.md) · [PROJECT_LOG.md](PROJECT_LOG.md)
