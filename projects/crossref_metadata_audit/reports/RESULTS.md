# Results: DOI Metadata Quality Audit (OpenAlex vs Crossref)

> **Preliminary results (v0.1).** The corpus precision has not been
> validated yet; numbers may change. See RESEARCH_METHODOLOGY.md and
> docs/LIMITATIONS.md.

**Data:** 100 DOIs, stratified sample from the Project 1 corpus (seed 20261216). Retrieved 2026-12-16 from the OpenAlex API and the Crossref REST API (public pool). **Status:** real results for local review. Publication requires the decision in [../../../DATA_RIGHTS_AUDIT.md](../../../DATA_RIGHTS_AUDIT.md).
**Independent analysis.** It is not endorsed by OpenAlex, Crossref, the University of Ottawa or the ScholCommLab. A difference between the sources is **not** an error in either source.

## 1. Coverage (denominator: 100 sampled DOIs)
| Outcome | DOIs |
|---|---:|
| Found in both | 93 |
| OpenAlex only | 7 |
| Crossref only | 0 |
| Neither | 0 |

All 7 "OpenAlex only" DOIs are registered with **DataCite**, not Crossref, according to Crossref's `/agency` endpoint. They are Zenodo (3), OSF, arXiv and two other repository DOIs (prefixes 10.17613 and 10.5683). Their absence from Crossref is expected and is not a coverage gap. "Crossref only" is 0 by construction, because the sample was drawn from OpenAlex.

## 2. Completeness (denominator: 93 DOIs found in both)
| Field | OpenAlex | Crossref |
|---|---:|---:|
| title | 100% | 100% |
| publication year / date | 100% | 97.8% |
| type | 100% | 100% |
| authors | 100% | 98.9% |
| ≥1 ORCID | 94.6% | 58.1% |
| journal / container | 95.7% | 91.4% |
| ISSN | 79.6% | 77.4% |
| publisher | 81.7% | 100% |
| references (count > 0) | 89.2% | 66.7% |

Completeness reflects each source's design, so it should not be read as quality:
- OpenAlex attaches ORCIDs through author disambiguation, whereas Crossref only holds ORCIDs that publishers deposited.
- OpenAlex `referenced_works` holds references matched to OpenAlex works, whereas Crossref `reference-count` counts references the publisher deposited. In 21 records, Crossref has no deposited references but OpenAlex has matched references from other sources.
- OpenAlex lacks a host organisation for some sources, while Crossref always records the depositing member as `publisher`.

## 3. Agreement (denominator per field: records with the field in both sources and comparable)
| Field | n | Agree | Near | Differ | Strict agreement |
|---|---:|---:|---:|---:|---:|
| title | 93 | 91 | 1 | 1 | 97.8% |
| publication year | 91 | 86 | – | 5 | 94.5% |
| publication date (at Crossref precision) | 91 | 80 | – | 11 | 87.9% |
| type (crosswalk) | 90 | 89 | – | 1 | 98.9% (3 not comparable) |
| number of authors | 92 | 89 | – | 3 | 96.7% |
| author names (all positions) | 92 | 83 | – | 9 | 90.2% |
| ORCID sets (strict equality) | 54 | 24 | – | 30 | 44.4% |
| journal / container title | 85 | 71 | 5 | 9 | 83.5% (89.4% lenient) |
| ISSN (any overlap) | 72 | 72 | – | 0 | 100% (55 identical sets) |
| publisher | 76 | 39 | – | 37 | 51.3% |
| references | – | – | – | – | not comparable (different definitions) |

## 4. What the divergences show (see `reports/generated/tables/divergences.csv`, generated locally; not included in the repository)
- **Dates.** In all 11 date divergences, and in all 5 year divergences, the OpenAlex date is *earlier* than Crossref's `issued`. In these records Crossref holds only the print date (no `published-online`), while OpenAlex documents that it "usually picks the earliest electronic-publication date". This is a difference of definition, not an error. Precision also differs: 55 of 91 Crossref `issued` dates have day precision, 24 month precision and 12 year precision. OpenAlex always gives a full date, filling missing parts with the 1st.
- **Titles.** On the first pass, 7 records differed only because Crossref stores the subtitle in a separate field. One record had double-escaped HTML in Crossref (`&lt;b&gt;`). The comparison rules now account for both cases (documented in [docs/DECISIONS.md](../../../docs/DECISIONS.md)). For transparency: under the first-pass rules, strict title agreement was 89.2% (83/93) and author-name agreement was 89.1% (82/92). The final rules give 97.8% and 90.2%. The remaining divergences include a title recorded in Portuguese in OpenAlex and in English in Crossref.
- **Authors.** Crossref sometimes lists **organisations or affiliations as authors**, for example a university name in an author slot. This shifts positions and changes counts. Name variants also occur: hyphenated or compound surnames, apostrophes, and a surname truncated in one source.
- **ORCID.** Strict equality is low (44%) because OpenAlex adds ORCIDs that publishers did not deposit. In 51 of the 54 records where Crossref has ORCIDs, **every** Crossref ORCID is also in OpenAlex.
- **Journal.** Most journal differences involve conference proceedings (9 of 14 differing or near). OpenAlex uses a normalised series name, for example "Euromicro … (PDP)", while Crossref uses the edition-specific proceedings title. A further 3 involve ebook platforms.
- **Publisher.** Different concepts are being compared. OpenAlex records the host organisation, for example "Nature Portfolio" or "Institute of Electrical and Electronics Engineers". Crossref records the depositing member, for example "Springer Science and Business Media LLC" or "IEEE", or a platform such as "FapUNIFESP (SciELO)". Low agreement is expected, and string matching is a weak test here.
- **Type.** Mapping both vocabularies to common categories gives 98.9% agreement. Unmappable values (`other`, `paratext`, `software-paper`) were excluded and reported, not forced into a category.

## 5. Limitations
n = 100 gives wide uncertainty. For example, a 95% interval around 88% agreement on 91 records spans 79.6% to 93.1% (Wilson score interval; 80 of 91). The frame consists of open-science works from Brazil and Canada only. Rules based on string matching can misclassify edge cases; they are documented and tested. All results are snapshots from 2026-12-16, and both databases change continuously.

## Figures
`figures/p2_completeness.png`, `figures/p2_agreement.png`.
