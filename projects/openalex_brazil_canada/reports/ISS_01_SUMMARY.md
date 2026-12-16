# ISS-01 summary: authorship truncation in OpenAlex list responses (corrected)

**Project:** Open Science Research Landscape: Brazil and Canada (OpenAlex). **Date:** 2026-12-16 (UTC).
**Scope of this document:** aggregate information only. The detailed record-level reconciliation is kept locally and is not part of this repository.

## Problem
OpenAlex **list** responses (filter, search, sample) show only the first 100 authorships of each work. Filters such as `authorships.institutions.country_code`, however, search **all** authorships. The first version (v1) collected the corpus through list responses and classified institution countries from the authorships returned. A work whose only Canadian institution appeared after position 100 therefore matched the search (through Canada) but was classified locally as "BR only".

## Detection
v1 counted 1,908 Canadian works, while the API `group_by` for the same query reported 1,912. v1 described the gap as "unexplained, plausibly an index refresh". That explanation was wrong.

## Cause
The official `is_authors_truncated` flag was retrieved for all 3,977 works. **19 works** were truncated in the list responses.

## Correction
Complete authorship lists for the 19 truncated works were fetched from the single-work endpoint. Each one was validated: the returned ID matches the request, more than 100 and fewer than 5,000 authorships, and the first 100 author IDs are identical to the list response. **19/19 were recovered.** The whole corpus was then reprocessed. Processing stops if any truncated work lacks a validated complete list.

## Impact
4 works were reclassified from **BR only** to **BR & CA**.

| Measure | v1 | v2 | Change |
|---|---:|---:|---:|
| Canada (full counting) | 1,908 | 1,912 | +4 |
| Brazil & Canada co-affiliated | 81 | 85 | +4 |
| BR only | 2,069 | 2,065 | −4 |
| Brazil (full counting) | 2,150 | 2,150 | 0 |
| Unique works (total) | 3,977 | 3,977 | 0 |

- **Years affected:** 2020, 2021 and 2023. Canada and BR & CA change by +1, +2 and +1 in those years. Brazil and the unique totals are unchanged in every year.
- **Institutions:** distinct institutions for Brazil are unchanged (373); for Canada, 471 → 472. No top-15 institution entered, left or changed rank. Seven institutions gained 1–3 works.
- **International collaboration, Canada:** 1,119 → 1,123 works (58.7% in v2). The unique total (1,500) and Brazil (462) are unchanged.
- With complete lists, both country counts match the API `group_by` exactly: Brazil 2,150; Canada 1,912.
- **Project 2** still samples from the v1 table. Its proportional allocation (n = 100) is identical with v1 or v2 labels. One sampled work's stratum label changes from BR only to BR & CA. Project 2's per-field rates are unweighted and do not use the label.

## Verification
- **15 new tests**, all on synthetic data. They cover truncation at 100, Canadian affiliations after position 100, very large consortia, failed, still-truncated, wrong-ID and capped responses that must block classification, and preservation of work identity.
- **Mutation test:** 4 mutants each reverted part of the fix in a temporary copy, and all 4 were caught (each made at least 2 of the 15 tests fail).
- **Integrity:** 311 of 313 files in the pre-correction manifest are byte-identical. The 2 that changed were changed on purpose: this project's `RESULTS.md` and a locally executed notebook.
- The v1 report is archived at [archive/RESULTS_v1.md](archive/RESULTS_v1.md).

## Remaining limitations
- Completeness of single-work responses is inferred from documented behaviour. That endpoint omits `is_authors_truncated`, and `authors_count` cannot be selected.
- The recovery was run about six hours after the collection.
- The construct validity of the phrase-search corpus (M-01) is not addressed by this correction.
