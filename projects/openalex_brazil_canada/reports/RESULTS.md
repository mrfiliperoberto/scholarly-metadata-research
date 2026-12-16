# Results: Open Science Research Landscape, Brazil and Canada (2015–2025)

> **Preliminary results (v0.1).** The corpus precision has not been
> validated yet; numbers may change. See RESEARCH_METHODOLOGY.md and
> docs/LIMITATIONS.md.

**Data:** OpenAlex API, queried 2026-12-16 (UTC). Core corpus: 3,977 unique works. **Status:** preliminary descriptive results (v0.1). Only aggregate results are published; no record-level data is distributed (see [DATA_RIGHTS_AUDIT.md](../../../DATA_RIGHTS_AUDIT.md)).
**Independent analysis.** It is not endorsed by OpenAlex, the University of Ottawa or the ScholCommLab.

> **Version 2 (corrected, ISS-01, 2026-12-16).** The first version classified countries from OpenAlex *list* responses, which show only the first 100 authorships of a work. Four works with a Canadian institution after position 100 were wrongly classified as "BR only". This version uses complete authorship lists for the 19 works flagged `is_authors_truncated`, fetched from the single-work endpoint. All numbers below are recomputed from the corrected tables (`data/processed_v2/`, `reports/generated/tables_v2/`: generated locally by the pipeline; not included in the repository) and shown in `figures/v2/`. The first-version report is preserved unchanged at [archive/RESULTS_v1.md](archive/RESULTS_v1.md) (its relative links and file paths refer to the first-version layout; the tables and figures it cites are generated locally and not included in the repository); the changes are summarised in [ISS_01_SUMMARY.md](ISS_01_SUMMARY.md). These are descriptive results, not definitive scientific findings, and the search-based corpus is not exhaustive.

All counts use the institutional-country definition. "Brazil" and "Canada" use full counting, so a co-affiliated work counts in both. Methods and definitions are in [RESEARCH_METHODOLOGY.md](../../../RESEARCH_METHODOLOGY.md).

## 1. Size of the corpus
| Measure | Works | Counting rule |
|---|---:|---|
| Unique works (BR or CA) | 3,977 | each work once |
| Brazil | 2,150 | ≥1 BR institution |
| Canada | 1,912 | ≥1 CA institution |
| Brazil & Canada co-affiliated | 85 | ≥1 BR and ≥1 CA institution |
| BR only / CA only | 2,065 / 1,827 | partition (2,065 + 1,827 + 85 = 3,977) |
| Any international collaboration | 1,500 | ≥2 institution countries |

Distinct entities: Brazil had 4,662 OpenAlex author IDs and 373 institutions; Canada had 4,675 author IDs and 472 institutions. (Author IDs are subject to OpenAlex disambiguation error; large consortium papers contribute many IDs.)

## 2. Evolution over time
| Year | Brazil | Canada | BR & CA | Unique |
|---|---:|---:|---:|---:|
| 2015 | 23 | 39 | 0 | 62 |
| 2017 | 49 | 78 | 2 | 125 |
| 2019 | 100 | 120 | 3 | 217 |
| 2021 | 172 | 211 | 11 | 372 |
| 2023 | 326 | 252 | 14 | 564 |
| 2024 | 405 | 264 | 15 | 654 |
| 2025 | 608 | 394 | 17 | 985 |

(Every year is in `generated/tables_v2/counts_by_year.csv` (generated locally; not included in the repository).)

- Both countries grew steadily. Canadian institutions had more matching works up to 2021, and Brazilian institutions had more from 2022 onwards.
- **Normalised by national output** (works per 10,000 OpenAlex works with an institution in the same country and year), Brazil rose from 1.1 to 19.1 and Canada from 2.6 to 21.3 between 2015 and 2025. Canada is higher in every year. The gap narrows sharply in 2025, so Brazil's larger absolute count since 2022 reflects its larger total output (≈319k vs 185k works in 2025) more than a higher intensity of open-science publication.
- 2025 accounts for 24.8% of the corpus. Part of the 2025 jump may reflect indexing practices (for example the timing of record ingestion) rather than publication behaviour, so it should be interpreted cautiously. 2025 may also still be incomplete.

## 3. Brazil–Canada collaboration
Only 85 works (2.1% of unique works) are co-affiliated with both countries. That is 4.0% of Brazil's works and 4.4% of Canada's. Four of the 85 (with 208 to 1,741 authorships each) have their first Canadian affiliation only after the 100th authorship. International collaboration of any kind is much more common for Canadian works (58.7%) than for Brazilian works (21.5%).

## 4. Document types (share of each country's works)
| Type | Brazil | Canada |
|---|---:|---:|
| article | 52.7% | 54.0% |
| review | 12.9% | 16.8% |
| conference-paper | 9.4% | 6.7% |
| dissertation | 8.0% | 2.1% |
| editorial | 7.1% | 3.2% |
| preprint | 1.9% | 5.3% |
| book-chapter | 2.5% | 2.7% |

Other types account for the remaining 5.4% (Brazil) and 9.2% (Canada).

Theses and editorials are relatively more frequent for Brazil, and preprints for Canada. These differences may reflect repository coverage in OpenAlex as much as publishing behaviour.

## 5. Open-access status (OpenAlex `oa_status`)
| Status | Brazil | Canada |
|---|---:|---:|
| diamond | 38.7% | 6.6% |
| gold | 18.5% | 33.6% |
| green | 17.5% | 22.5% |
| hybrid | 7.1% | 13.4% |
| bronze | 4.5% | 5.3% |
| closed | 13.8% | 18.6% |

The national baselines (all works, 2015–2025) show the same contrast: diamond is 38.7% of all Brazilian works and 6.5% of all Canadian works. The high diamond share therefore reflects Brazil's publishing system, not a feature of open-science research. OpenAlex defines *diamond* as "no fee on record", which is not a confirmed fee-free journal. The share of works with an open copy (`is_oa`) rose from 61% to 89% for Brazil and from 69% to 89% for Canada (2015 → 2025). **Open access is not the same as open science.**

Brazil's open share rises sharply between 2018 and 2019 (closed: 39.7% → 14.0%; n = 68 → 100). The cause has not yet been investigated.

## 6. Citations (descriptive only)
Medians for 2015–2025 are 2 citations for Brazil (IQR 0–7, 36% uncited) and 8 for Canada (IQR 1–34, 18% uncited). Within each publication year, Canadian medians are also higher (2019: 4.5 vs 15; 2023: 2 vs 10). Possible explanations that were not tested include language (for example, whether Portuguese-language works are less cited in international indexes), document types (dissertations, editorials and conference papers), field mix and collaboration patterns. These figures are counts of matched citations in OpenAlex on 2026-12-16. **They do not measure quality**, and the analysis does not support causal claims.

## 7. Institutions (top 5; full lists of 15 in `generated/tables_v2/top_institutions.csv`, generated locally; not included in the repository)
- **Brazil:** Universidade de São Paulo (269), UFRGS (164), IBICT (144), Fiocruz (121) and UFMG (120). IBICT, the national institute for scientific information, may appear because of its role in open-access infrastructure (not tested).
- **Canada:** University of Toronto (355), McGill (224), UBC (181), University of Ottawa (173) and McMaster (147). Hospital research institutes also appear (Ottawa Hospital Research Institute, 136), possibly reflecting health-research and meta-research activity (not tested).

## 8. Data quality
3,977 records were read and 0 were duplicates. There were 0 invalid dates and 0 year/date mismatches. 319 works have no DOI (8.0%), 165 have no primary source (4.1%; mostly preprints, conference papers and dissertations) and 1 has no title. 71 works have authorship-country lists that differ from institution countries. 19 works had their authorship list truncated at 100 in the list response (official `is_authors_truncated` flag) and were completed from the single-work endpoint (19/19 recovered). With complete lists, both country counts match the API `group_by` exactly (Brazil 2,150; Canada 1,912). The first version reported Canada 1,908 and called the gap unexplained; the cause was the truncation. See `data/processed_v2/quality_report.json` and `data/processed_v2/authorship_recovery_audit.csv` (generated locally; not included in the repository).

## Figures
Corrected figures are in `figures/v2/`: `p1_counts_by_year.png`, `p1_per_10k_national.png`, `p1_type_distribution.png`, `p1_oa_status.png`, `p1_oa_share_by_year.png`, `p1_citations_by_year.png`, `p1_top_institutions.png`, `p1_sensitivity.png`. The first-version figures remain in `figures/` for traceability (generated locally; not included in the repository).
