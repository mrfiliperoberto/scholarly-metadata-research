# Data Dictionary

No abstracts or full text are present in any file. Real-data files are local and git-ignored: every data file and generated table described below is generated locally and not included in the repository.

## Project 1: raw records (`projects/openalex_brazil_canada/data/raw/core/page_NNNNN.jsonl`)
Schema `oa_bc.work.v1`, one OpenAlex work per line, whitelisted from the API fields requested with `select` = `id, doi, title, publication_year, publication_date, type, authorships, primary_location, open_access, cited_by_count, locations_count, countries_distinct_count, institutions_distinct_count`.

| Field | Type | Notes |
|---|---|---|
| schema | str | `oa_bc.work.v1` (`SYNTHETIC` for synthetic records) |
| id | str | OpenAlex work URI |
| doi | str or null | As returned (`https://doi.org/...`) |
| title | str or null | |
| publication_year / publication_date | int / str | ISO date. OpenAlex: earliest public date |
| type | str | OpenAlex work type |
| cited_by_count | int or null | Matched citations at query time |
| locations_count, countries_distinct_count, institutions_distinct_count | int | As reported by OpenAlex |
| open_access | obj | `is_oa`, `oa_status`, `any_repository_has_fulltext` |
| primary_location | obj or null | `source_id`, `source_name`, `source_type`, `issn_l`, `host_organization_name`, `is_oa`, `license`, `version` |
| authorships[] | list | `author_position`, `author_id`, `has_orcid` (bool), `institutions[]` (`id`, `display_name`, `ror`, `country_code`, `type`), `countries[]`, `is_corresponding`. **No author names, raw author strings or raw affiliation strings.** |
| schema_problems | list[str] | Non-fatal validation notes |

`checkpoint.json` / `manifest.json`: filter, select, paging mode, pages and records written, reported total, start and finish times, truncation flag.
`data/raw/api_counts.json`: count-only results per strategy (filter, expression, group_by, query time, totals per country, optional per-year), plus national baselines (per year, per OA status).

## Project 1: ISS-01 authorship recovery (`data/raw/authorship_recovery/`)
- `truncation_flags.json`: `{work_id: true | false | null}` for every corpus work, the official `is_authors_truncated` flag from the list endpoint (`select=id,is_authors_truncated`), plus query times, cost and counts (`n_truncated`, `n_unknown`).
- `recovered_authorships.json`: one entry per truncated work: `status` (`ok`, `failed`, `still_truncated`, `id_mismatch`, `invalid_payload`, `not_longer_than_list`), `http_status`, `retrieved_at`, `n_authorships_single`, `is_authors_truncated_single` (absent on this endpoint → null) and, for `ok`, the complete `authorships[]` in the same slim schema as the raw pages (**no author names, raw author strings or raw affiliation strings**). Also serves as the resumable checkpoint.

## Project 1: processed tables (`data/processed/*.csv` = first version; `data/processed_v2/*.csv` = corrected version, ISS-01)
Both versions have the columns below; v2 adds `authors_truncated_in_list` and `authorships_complete` (null in v1/synthetic outputs) and `authorship_recovery_audit.csv`: one row per truncated work with `n_authorships_list`, `n_authorships_single`, `n_authorships_recovered`, `list_prefix_matches` (first 100 author IDs identical), `n_institution_links_full`, `n_institutions_without_country_full`, `institution_countries_list/full`, `country_group_list/full`, `classification_changed`, `recovery_status`, `http_status`, `retrieved_at`, `error`. No names.

**works.csv** (one row per unique work)

| Column | Meaning |
|---|---|
| work_id, doi_original, doi | OpenAlex ID; DOI as returned; normalised DOI (null if invalid or missing) |
| title, publication_year, publication_date, type | as above (`publication_date` null if invalid) |
| date_invalid, date_year_mismatch | quality flags |
| cited_by_count | nullable integer (missing ≠ 0) |
| is_oa, oa_status | OpenAlex OA fields |
| source_id, source_name, source_type | primary location source |
| n_authorships, n_institution_links, n_institutions_without_country | counts |
| institution_countries, n_institution_countries | `;`-joined ISO codes from linked institutions |
| authorship_countries | `;`-joined `authorships[].countries` (may include raw-string inference) |
| has_br, has_ca | institutional association with each country |
| country_group | `BR only` / `CA only` / `BR & CA` / null (out of scope) |
| international_collaboration | ≥2 institution countries |
| countries_definition_mismatch | institution countries ≠ authorship countries |

**work_country.csv**: one row per work per study country (full counting).
**work_institution.csv**: one row per work and distinct institution (`institution_id`, `institution_name`, `country_code`, `institution_type`, `ror`).
**work_author.csv**: one row per authorship with an author ID (`author_id`, `author_position`, `affiliated_br`, `affiliated_ca`, `has_orcid`).
**quality_report.json**: indicators with an explicit denominator. **file_hashes.json**: SHA-256 of the CSVs.

## Project 1: generated tables (`reports/generated/tables/*.csv`)
`counts_by_year`, `country_totals`, `type_distribution`, `oa_status_distribution`, `oa_share_by_year`, `collaboration`, `citations_overall`, `citations_by_year`, `entity_counts`, `top_institutions`, `share_of_national_output`, `sensitivity`. Each table states its counting rule in a column or in the generating function's docstring (`src/oa_bc/analysis.py`).

## Project 2
**data/processed/sample.csv**: `work_id, doi_original, doi_norm, publication_year, type, country_group, period, stratum`. **sample_allocation.csv**: frame size, sample size and sampling fraction per stratum. **sample_meta.json**: seed, size, frame size, exclusions, SHA-256 of the source `works.csv`.

**data/raw/openalex_records.jsonl**: `{doi, record}`, where `record` has `id, doi, title, publication_year, publication_date, type, referenced_works_count, authorships[] (author_position, display_name, raw_author_name, orcid), source (display_name, issn, issn_l, type, host_organization_name)` or is null.
**data/raw/crossref_records.jsonl**: `{doi, record, agency}`, where `record` has `DOI, title, subtitle, issued, published-print, published-online, published, type, container-title, ISSN, issn-type, publisher, reference-count, references-count, is-referenced-by-count, member, prefix, deposited, author[] (given, family, name, ORCID, sequence)` or is null. **No abstract, reference list, link or affiliation.**
**data/raw/cache/**: per-request cache of the same whitelisted records.

**data/processed/comparison.csv** (one row per sampled DOI)

| Column | Meaning |
|---|---|
| doi, stratum, country_group, period, crossref_agency | sample metadata; registration agency (`crossref`, `datacite`, …) |
| found_openalex, found_crossref | record retrieved |
| `<field>_status` for title, publication_year, publication_date, type, authors_count, authors_names, orcids, journal, issn, publisher, references | `agree`, `near`, `disagree`, `only_openalex`, `only_crossref`, `both_missing`, `not_comparable`, `record_missing` |
| title_similarity, journal_similarity | SequenceMatcher ratio on normalised text |
| title_agrees_with_subtitle | agreement reached only with Crossref `subtitle` |
| year_diff, date_diff_days, crossref_date_precision, oa_date_matches_other_crossref_date | date details |
| openalex_type, crossref_type | raw types |
| n_authors_*, author_positions_matched_share | author details |
| n_orcid_*, crossref_orcids_subset_of_openalex | ORCID details |
| openalex_source_type, issn_sets_identical | source details |
| references_openalex, references_crossref | counts (different definitions) |

Generated tables: `coverage.csv`, `field_metrics.csv`, `status_counts.csv`, `type_crosstab.csv`, `divergences.csv`.
