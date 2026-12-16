# Research Methodology

This document covers both projects. Numbers quoted here come from the run of 2026-12-16 (UTC) and can be regenerated with [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md). No literature review was carried out for this portfolio, so the work makes **no claim of scientific novelty**. It is a methods demonstration on open data.

---

## Project 1: Open Science Research Landscape, Brazil and Canada (2015–2025)

### Research question and objectives
*How has scholarly production related to open science evolved in Brazil and Canada between 2015 and 2025, considering the institutional affiliations of the works?*

Operationally, the corpus consists of works retrieved by open-science search terms in titles and abstracts; it measures output matching these terms, not all open-science research (precision not yet validated; see Limitations).

1. Identify works related to open science in OpenAlex.
2. Compare works associated with Brazilian and Canadian institutions.
3. Describe temporal evolution, in absolute counts and relative to each country's total indexed output.
4. Describe open-access status, citation counts (descriptively) and the institutions involved.

### Motivation
Open science is a policy priority in both countries. Both have national open-science initiatives and funder policies, but this repository does not analyse those policies. Brazil has a large non-commercial, SciELO-based journal system, and Canada has a research system strongly connected to US and European partners. Comparing the two shows how bibliometric measures behave across different publishing ecosystems, languages and indexing coverage.

### Data source
OpenAlex REST API (`https://api.openalex.org`), queried on 2026-12-16 without an API key. OpenAlex aggregates metadata from Crossref, institutional repositories, publisher sites and other sources. Its coverage and metadata quality vary by source.

### Operational definitions
| Concept | Definition used |
|---|---|
| **Work associated with a country** | ≥1 institution linked to any authorship has `country_code` = BR (or CA). This is **institutional affiliation, not author nationality**. Filter: `authorships.institutions.country_code`. |
| Unique works | Each OpenAlex work ID counted once (union of BR and CA). |
| Works per country (full counting) | A work with both BR and CA institutions counts once for each country, so per-country counts sum to more than the unique total. |
| Brazil–Canada collaboration | Work linked to ≥1 BR **and** ≥1 CA institution (co-affiliation). |
| International collaboration | ≥2 distinct institution countries (any partner). Publishing in a foreign journal is *not* collaboration. |
| Author counts | Distinct OpenAlex author IDs affiliated with an institution in the country on ≥1 corpus work. These are affected by author-disambiguation error. |
| Institution counts | Distinct OpenAlex institution IDs with that country code. |
| Affiliation without country | Institution with a null `country_code`. Kept and counted, never assigned to a country (0 cases in the real corpus). |
| Open-access status | OpenAlex `oa_status` (diamond, gold, hybrid, bronze, green, closed) as computed by OpenAlex at query time. **Open access is one dimension of open science, not a measure of it.** OpenAlex defines *diamond* as "no fee on record", not a confirmed fee-free journal. |
| Citations | OpenAlex `cited_by_count` on the query date. This counts successful reference matches in OpenAlex. **It is not a quality indicator.** |

### Search strategy
OpenAlex `title_and_abstract.search` performs a stemmed, server-side match against titles and abstracts. Abstracts are used **only server-side** to match records. They are never requested (`select` excludes them) and never stored.

**Core strategy (collected at record level).** Phrase search for the umbrella concept and its direct equivalents in the main languages of both countries:

`"open science" OR "open research" OR "open scholarship" OR "ciência aberta" OR "ciencia abierta" OR "science ouverte"`

The terms were chosen for these reasons:
- *Open science*, *open research* and *open scholarship* are used near-interchangeably for the umbrella concept. Funders and publishers tend to prefer *open research*, and the humanities tend to prefer *open scholarship*.
- Portuguese and Spanish equivalents are required because a large share of Brazilian output is published in Portuguese or Spanish (SciELO). French is required for Canada.
- *Open access*, *open data*, *open peer review* and *preregistration* are **dimensions** of open science, not synonyms. They were kept out of the core definition and measured separately (count-only "related" strategies).
- Five OR operators were used. OpenAlex limits searches with more than five boolean operators to 1 req/s, so this kept the core query within the faster tier.

Filters: `authorships.institutions.country_code:BR|CA`, `publication_year:2015-2025`. No type filter, so all document types are kept and reported.

**Sensitivity analysis (aggregate counts via `group_by`).**

| Strategy | Change from core | BR | CA | Unique BR∪CA |
|---|---|---:|---:|---:|
| core | – | 2,150 | 1,912 | 3,977 |
| core_english_only | English terms only | 1,452 | 1,868 | 3,238 |
| narrow_title_only | title only | 498 | 295 | 775 |
| core_authorship_countries | `authorships.countries` instead of institution country | 2,161 | 1,940 | 4,016 |
| broad_union | core + open access/data/peer review/preregistration | 8,806 | 6,615 | 15,170 |
| related_open_access | "open access", "acesso aberto", "libre accès" | 7,183 | 4,081 | 11,108 |
| related_open_data | "open data", "data sharing", "dados abertos", "données ouvertes" | 2,342 | 2,959 | 5,192 |
| related_open_peer_review | "open peer review" | 53 | 34 | 84 |
| related_preregistration | "preregistration", "pre-registration", "registered report" | 183 | 1,046 | 1,200 |

The sensitivity analysis shows three things:
- The language of the terms has a large, asymmetric effect. Dropping non-English terms removes 32% of Brazilian works but 2% of Canadian works. **An English-only strategy would understate Brazil and reverse the ranking of absolute counts (the normalised per-10,000 comparison is unchanged).** Note that this measures the language of the search terms, not the language of the works.
- Restricting matches to the title removes about 80% of works. Many works mention open science only in the abstract.
- The definition of "country" matters little here (+0.5% BR, +1.5% CA with `authorships.countries`). That field can also contain countries inferred from raw affiliation strings when no institution was matched.

The corpus is **not exhaustive**. Works about open science that use none of these phrases are missed, and works that mention a phrase in passing are included.

### Collection
- Endpoint `/works`, `select` = 13 top-level fields (see [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)). Paging used `page` and `per_page=100`, because cursor paging past the first page requires an API key and none was created. The client enforces the documented limit of 10,000 results for this mode.
- 40 pages were collected, giving 3,977 records. This equals `meta.count`, so the collection was not truncated (cap = 5,000). There were 0 duplicate IDs.
- Throttle: ≤4 req/s. Retries: 5 with exponential backoff and `Retry-After` handling. A budget guard stops collection when the remaining daily budget falls below $0.02.
- Cost, from the API's `X-RateLimit-*` response headers: $0.0400 for the collection and $0.0134 for the sensitivity and baseline counts. Together with about $0.0014 of manual pre-checks, that is roughly $0.055 of the shared daily keyless budget ($0.10/day for keyless use, as documented by OpenAlex on 2026-12-12; the pricing page updated on 2026-12-16 no longer mentions keyless usage). $0.0452 remained at the end.
- Records were reduced to a whitelist before writing. Author names, raw author strings and raw affiliation strings are discarded (data minimisation).
- **Authorship truncation (ISS-01, corrected).** In list responses, OpenAlex shows only the first 100 authorships of a work; `is_authors_truncated` marks works with more. Filters such as `authorships.institutions.country_code` search every authorship, so a work can match the `CA` filter while its Canadian institution is not in the list response. The official flag was read for all 3,977 works (80 list calls, $0.008): 19 are truncated. Their complete lists (108 to 1,741 authorships; 4,706 authorships beyond the first 100 in total) were fetched from the single-work endpoint (no charge), validated (ID, documented absence of the flag, more than 100 and fewer than 5,000 authorships, first 100 author IDs unchanged) and used for classification. 19/19 were recovered. Processing stops if any truncated work lacks a validated complete list.

### Cleaning and validation
- Deduplication by OpenAlex work ID: 0 duplicates.
- Dates were parsed strictly as ISO dates. Invalid dates become null and are flagged; no default is substituted. Year/date consistency was checked. Result: 0 invalid, 0 mismatched.
- Missing values are kept as missing (never coerced to 0). There are 319 works without a DOI, 165 without a primary source, 1 without a title and 0 without a citation count.
- 71 works (72 in the first version) have authorship countries that differ from the institution countries (for example an extra US entry inferred from a raw string). They are kept and classified by institution country.
- Country counts were cross-checked against the API `group_by`. With complete authorship lists both match exactly (Brazil 2,150; Canada 1,912). **Correction:** the first version reported Canada as 1,908 and described the difference as "unexplained, plausibly an index refresh". That explanation was wrong: the cause was the truncation described above, which placed 4 works with a Canadian institution after position 100 in "BR only". The first-version numbers are preserved for traceability (`data/processed/` (generated locally; not included in the repository), `reports/archive/RESULTS_v1.md`); the numbers in the results belong to the corrected version. See [ISS_01_SUMMARY.md](projects/openalex_brazil_canada/reports/ISS_01_SUMMARY.md).

### Results (descriptive)
Corrected tables are in `projects/openalex_brazil_canada/reports/generated/tables_v2/` (generated locally; not included in the repository); first version in `tables/`. The narrative report is [projects/openalex_brazil_canada/reports/RESULTS.md](projects/openalex_brazil_canada/reports/RESULTS.md).

---

## Project 2: DOI Metadata Quality Audit (OpenAlex vs Crossref)

### Research question
*How complete and consistent are selected bibliographic metadata fields across OpenAlex and Crossref for the same DOI records?*

### Sample
- **Frame:** the 3,658 Project 1 works that have a valid DOI. The 319 works without a DOI were excluded and reported. The frame was built from the **first-version** Project 1 table, before the ISS-01 correction; Project 2 was not re-run. One sampled DOI (10.1016/j.softx.2021.100658, W2996762233) is labelled stratum "BR only | 2019-2021" but is "BR & CA" in the corrected version. The proportional allocation would be unchanged; per-field results are unweighted and do not use the stratum label.
- **Design:** stratified random sample of n = 100. The strata are country group (BR only, CA only, BR & CA) × period (2015–18, 2019–21, 2022–25). Allocation is proportional, using the largest-remainder method, with ≥1 per stratum. The seed is fixed (20261216), and sampling does not depend on the order of the input file.
- **Not selected on completeness.** Records with missing fields enter at their natural rate.
- **Selection bias:**
  1. Every DOI comes from OpenAlex, so "Crossref only" and "missing from both" are structurally near zero. The audit cannot estimate Crossref records that OpenAlex lacks.
  2. The frame consists of open-science works from two countries and is not representative of all DOIs.
  3. The BR & CA strata are oversampled by the minimum-one rule (1 per stratum).

### Retrieval
- Each normalised DOI was retrieved from OpenAlex (`/works/doi:{doi}`, no charge) and from Crossref (`/works/{doi}`, public pool, ≤1 req/s, identifying User-Agent, no e-mail).
- For DOIs that Crossref did not have, `/works/{doi}/agency` identified the registration agency.
- Crossref records were reduced to a whitelist before caching. Abstracts, reference lists, full-text links and affiliations are dropped. Only the reference *count* is kept.

### DOI normalisation
The following steps were applied: remove whitespace; strip `https://doi.org/`, `http://doi.org/`, `https://dx.doi.org/`, `http://dx.doi.org/` and `doi:`; **lowercase ASCII letters only**; validate the `10.NNNN/suffix` shape; never decode percent-encoding. The DOI Handbook (2025, "Case Insensitivity of the DOI Name") limits case-insensitivity to the Basic Latin block. The original DOI is kept in `doi_original`.

### Field equivalence and comparison rules
| Field | OpenAlex | Crossref | Rule |
|---|---|---|---|
| title | `title` (often includes subtitle) | `title[0]` (+ `subtitle[0]`) | Normalise: unescape HTML (twice), strip tags, Unicode NFKD, remove accents, casefold, drop punctuation, drop leading "the". Status *agree* if equal. If not, *agree* if equal to "title: subtitle". *Near* if SequenceMatcher ≥ 0.90. Otherwise *disagree*. |
| publication_year | `publication_year` | `issued` year | equal |
| publication_date | `publication_date` ("earliest electronic-publication date") | `issued` (earliest of print/online known to Crossref; may be partial) | Compared at Crossref's precision (year, month or day) |
| type | `type` (OpenAlex vocabulary) | `type` (Crossref vocabulary) | Crosswalk to categories article / proceedings / preprint / chapter / book / dataset / dissertation / report / standard / peer-review. Unmapped values → *not comparable*. |
| authors_count | len(`authorships`) | len(`author`) | equal |
| authors_names | `display_name` | `family` (or `name` for organisations) | Position-wise. Match if all family-name tokens occur in the OpenAlex name, or if the space-free family name (≥4 characters) is a substring. Record *agrees* only if counts are equal and every position matches. |
| orcids | ORCIDs on authorships (includes disambiguation-derived) | ORCIDs deposited by the publisher | Strict set equality. A second indicator records whether Crossref's set ⊆ OpenAlex's. |
| journal | `primary_location.source.display_name` | `container-title[0]` | Same as title |
| issn | `source.issn` | `ISSN` | Agree if the sets intersect (hyphens removed). Identical sets reported separately. |
| publisher | `source.host_organization_name` | `publisher` (the Crossref member) | Normalised equality or containment. **Different concepts** (host organisation vs depositing member). |
| references | `referenced_works_count` (references matched to OpenAlex works) | `reference-count` (references deposited) | **Not equivalent.** Completeness only (count > 0); no agreement computed. |

### Metrics and denominators
- **Coverage**: found in both / OpenAlex only / Crossref only / neither. Denominator: all 100 sampled DOIs.
- **Completeness per source**: the share of DOIs found in both sources (n = 93) where the field is present in that source.
- **Agreement rate**: agree ÷ records where the field is present in **both** sources and comparable. Strict rate: *near* counts as divergence. Lenient rate: *near* counts as agreement.
- **Divergence rate**: 1 − strict agreement rate, on the same denominator.
- Records missing in a source are labelled `record_missing` and excluded from field denominators. Agreement is **never** computed on missing records.
- A divergence is a **difference**, not an error. Sources differ in update cycles, normalisation and field definitions, and neither source is treated as ground truth.

### Results
See [projects/crossref_metadata_audit/reports/RESULTS.md](projects/crossref_metadata_audit/reports/RESULTS.md).

---

## Ethics
- Only public bibliographic metadata is used. There is no profiling of individuals, and results are aggregated.
- Project 1 stores no author names. Project 2 stores names for ≤100 records locally because author agreement is one of the audited fields.
- No credentials were created, and the owner's e-mail was not sent to any service.
