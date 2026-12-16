# Results: Open Science Research Landscape, Brazil and Canada (2015–2025)

**Data:** OpenAlex API, queried 2026-12-16 (UTC). Core corpus: 3,977 unique works. **Status:** descriptive results from a real collection, for local review only. Publication requires the decision recorded in [../../../DATA_RIGHTS_AUDIT.md](../../../DATA_RIGHTS_AUDIT.md).
**Independent analysis.** It is not endorsed by OpenAlex, the University of Ottawa or the ScholCommLab.

All counts use the institutional-country definition. "Brazil" and "Canada" use full counting, so a co-affiliated work counts in both. Methods and definitions are in [RESEARCH_METHODOLOGY.md](../../../RESEARCH_METHODOLOGY.md).

## 1. Size of the corpus
| Measure | Works | Counting rule |
|---|---:|---|
| Unique works (BR or CA) | 3,977 | each work once |
| Brazil | 2,150 | ≥1 BR institution |
| Canada | 1,908 | ≥1 CA institution |
| Brazil & Canada co-affiliated | 81 | ≥1 BR and ≥1 CA institution |
| BR only / CA only | 2,069 / 1,827 | partition (2,069 + 1,827 + 81 = 3,977) |
| Any international collaboration | 1,500 | ≥2 institution countries |

Distinct entities: Brazil had 4,648 OpenAlex author IDs and 373 institutions; Canada had 4,640 author IDs and 471 institutions.

## 2. Evolution over time
| Year | Brazil | Canada | BR & CA | Unique |
|---|---:|---:|---:|---:|
| 2015 | 23 | 39 | 0 | 62 |
| 2017 | 49 | 78 | 2 | 125 |
| 2019 | 100 | 120 | 3 | 217 |
| 2021 | 172 | 209 | 9 | 372 |
| 2023 | 326 | 251 | 13 | 564 |
| 2024 | 405 | 264 | 15 | 654 |
| 2025 | 608 | 394 | 17 | 985 |

(Every year is in `tables/counts_by_year.csv`.)

- Both countries grew steadily. Canadian institutions had more matching works up to 2021, and Brazilian institutions had more from 2022 onwards.
- **Normalised by national output** (works per 10,000 OpenAlex works with an institution in the same country and year), Brazil rose from 1.1 to 19.1 and Canada from 2.6 to 21.3 between 2015 and 2025. Canada is higher in every year. The gap narrows sharply in 2025, so Brazil's larger absolute count since 2022 reflects its larger total output (≈319k vs 185k works in 2025) more than a higher intensity of open-science publication.
- 2025 accounts for 24.8% of the corpus. Part of the 2025 jump may reflect indexing practices (for example the timing of record ingestion) rather than publication behaviour, so it should be interpreted cautiously. 2025 may also still be incomplete.

## 3. Brazil–Canada collaboration
Only 81 works (2.0% of unique works) are co-affiliated with both countries. That is 3.8% of Brazil's works and 4.2% of Canada's. International collaboration of any kind is much more common for Canadian works (58.6%) than for Brazilian works (21.5%).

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

Theses and editorials are relatively more frequent for Brazil, and preprints for Canada. These differences may reflect repository coverage in OpenAlex as much as publishing behaviour.

## 5. Open-access status (OpenAlex `oa_status`)
| Status | Brazil | Canada |
|---|---:|---:|
| diamond | 38.7% | 6.6% |
| gold | 18.5% | 33.5% |
| green | 17.5% | 22.6% |
| hybrid | 7.1% | 13.4% |
| bronze | 4.5% | 5.3% |
| closed | 13.8% | 18.7% |

The national baselines (all works, 2015–2025) show the same contrast: diamond is 38.7% of all Brazilian works and 6.5% of all Canadian works. The high diamond share therefore reflects Brazil's publishing system, not a feature of open-science research. OpenAlex defines *diamond* as "no fee on record", which is not a confirmed fee-free journal. The share of works with an open copy (`is_oa`) rose from 61% to 89% for Brazil and from 69% to 89% for Canada (2015 → 2025). **Open access is not the same as open science.**

## 6. Citations (descriptive only)
Medians for 2015–2025 are 2 citations for Brazil (IQR 0–7, 36% uncited) and 8 for Canada (IQR 1–33, 18% uncited). Within each publication year, Canadian medians are also higher (2019: 4.5 vs 15; 2023: 2 vs 10). Possible explanations that were not tested include language (Portuguese-language works are less cited in international indexes), document types (dissertations, editorials and conference papers), field mix and collaboration patterns. These figures are counts of matched citations in OpenAlex on 2026-12-16. **They do not measure quality**, and the analysis does not support causal claims.

## 7. Institutions (top 5; full lists of 15 in `tables/top_institutions.csv`)
- **Brazil:** Universidade de São Paulo (269), UFRGS (164), IBICT (144), Fiocruz (121) and UFMG (120). IBICT, the national institute for scientific information, appears because of its role in open-access infrastructure.
- **Canada:** University of Toronto (353), McGill (224), UBC (179), University of Ottawa (173) and McMaster (147). Hospital research institutes also appear (Ottawa Hospital Research Institute, 135), which points to health-research and meta-research activity.

## 8. Data quality
3,977 records were read and 0 were duplicates. There were 0 invalid dates and 0 year/date mismatches. 319 works have no DOI (8.0%), 165 have no primary source (4.1%; mostly preprints, conference papers and dissertations) and 1 has no title. 72 works have authorship-country lists that differ from institution countries. The Canadian count is 1,908 locally and 1,912 in the API group_by (−0.2%, unexplained). See `data/processed/quality_report.json`.

## Figures
`figures/p1_counts_by_year.png`, `p1_per_10k_national.png`, `p1_type_distribution.png`, `p1_oa_status.png`, `p1_oa_share_by_year.png`, `p1_citations_by_year.png`, `p1_top_institutions.png`, `p1_sensitivity.png`.
