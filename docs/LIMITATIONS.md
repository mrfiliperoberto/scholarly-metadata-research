# Limitations

## Shared
- **Snapshots.** All results reflect the state of OpenAlex and Crossref on 2026-12-16. Both change continuously, through re-indexing, merged records and updated citation counts.
- **No literature review.** The work makes no claim of novelty and does not position the findings within prior research.
- **Descriptive only.** No causal inference, no statistical modelling, and no claims about quality or impact.

## Project 1
- **Search-based corpus.** The corpus is defined by phrase matching in titles and abstracts, which has both false negatives (works on open-science topics that do not use these phrases) and false positives (passing mentions). Recall and precision were not measured against a manually labelled gold standard. A recommended next step is to code a random sample of about 200 records by hand.
- **Language coverage.** Only EN/PT/ES/FR phrases are used. Stemming behaviour for non-English phrases was not verified in detail.
- **Server-side abstract matching.** OpenAlex abstract availability varies by publisher ("availability and publisher restrictions"), so recall varies by publisher and country in ways that are not observable here.
- **Coverage of OpenAlex.** Inclusion of Brazilian and Canadian output, especially theses, conference proceedings and regional journals, depends on OpenAlex sources. Differences in document types may reflect coverage rather than behaviour.
- **Institution matching.** Affiliations that OpenAlex could not match to an institution are absent from the institutional definition. 71 works (corrected version; 72 in the first version) show differences between authorship countries and institution countries.
- **Author counts** depend on OpenAlex author disambiguation (splits and merges).
- **Citations** depend on the citation window, field, language, document type and OpenAlex reference matching. They are not a quality measure, and BR vs CA comparisons of citations are confounded.
- **Full counting** gives each country full credit for co-affiliated works. Fractional counting was not computed.
- **Recent years.** 2025 (24.8% of the corpus) may be incomplete and affected by indexing timing.
- **Authorship truncation in list responses (ISS-01, corrected).** OpenAlex list responses show only the first 100 authorships of a work, while filters such as `authorships.institutions.country_code` search every authorship. The first version classified countries from the list response and misclassified 4 works as "BR only" (Canada 1,908 instead of 1,912; co-affiliated 81 instead of 85). It described the gap as "unexplained, plausibly an index refresh"; that explanation was wrong. The corrected version (v2) completes the 19 works flagged `is_authors_truncated` from the single-work endpoint, and both country counts now match `group_by`. Remaining limits: completeness of a single-work response is inferred from documented behaviour (the endpoint omits `is_authors_truncated`; more than 100 and fewer than 5,000 authorships), because `authors_count` cannot be selected; the recovery was fetched about six hours after the collection (14:29–14:31 vs 08:40–08:41 UTC), so the two snapshots differ in time (the first 100 author IDs matched in all 19 works, so no change was detected in the overlapping part). Project 2 still uses the first-version `works.csv` (generated locally; not included in the repository) as its sampling frame (see [ISS_01_SUMMARY.md](../projects/openalex_brazil_canada/reports/ISS_01_SUMMARY.md)).
- **Keyless paging** limits record-level collection to 10,000 results per query. This was not binding here.

## Project 2
- **n = 100**, so estimates are imprecise (roughly ±7 percentage points at 95% for agreement rates near 88%). Strata with one unit (BR & CA) support no stratum-level inference.
- **Frame bias.** All DOIs come from OpenAlex and from an open-science corpus of two countries. "Crossref only" cannot be observed and the results do not generalise to all DOIs.
- **Rule dependence.** Agreement depends on the normalisation and matching rules (D11–D13 in [DECISIONS.md](DECISIONS.md)). Two of these rules (subtitle, double-escaped HTML) were added after inspecting the real divergences. First-pass rates are reported alongside the final rates in [the results](../projects/crossref_metadata_audit/reports/RESULTS.md).
- **Non-equivalent fields** (publisher, references, and ORCID partly) are compared descriptively. Agreement on these fields says more about definitions than about correctness.
- **Ground truth is unknown.** A divergence is not attributed to either source as an error.
