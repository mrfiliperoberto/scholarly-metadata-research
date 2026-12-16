# Data Rights Audit

**Status of this document:** working audit prepared by the project's automated assistant for **human review**. It is not legal advice. Where the sources conflict or say nothing, the item is marked `REQUIRES_REVIEW` and treated as **not permitted** until a human decides.

**Verification window:** 2026-12-16, approx. 08:20–08:40 UTC (05:20–05:40 local, UTC−3).
**Method:** official pages fetched directly (web fetch) and, for the OpenAlex Terms of Service, the canonical PDF was downloaded and its text extracted locally with `pypdf`. Verbatim quotes are marked with quotation marks; everything else is paraphrase. Earlier summaries, other models' reports and the task brief were **not** used as evidence.

Per-project summaries: [projects/openalex_brazil_canada/DATA_RIGHTS_AUDIT.md](projects/openalex_brazil_canada/DATA_RIGHTS_AUDIT.md), [projects/crossref_metadata_audit/DATA_RIGHTS_AUDIT.md](projects/crossref_metadata_audit/DATA_RIGHTS_AUDIT.md).

---

## 1. Summary of decisions

| Operation | OpenAlex | Crossref | Basis |
|---|---|---|---|
| Access the API without registration | PERMITTED | PERMITTED | OA ToS "Users Are Not Required to Register to Use Most Features"; Crossref: "Anyone can access the REST API, no signup or registration is required." |
| Collect bibliographic metadata for local research use | PERMITTED | PERMITTED | OA ToS grants a "limited license to access and use the free features of the Service, including the Database, Data"; data released CC0. Crossref: metadata "reusable without restriction, with the exception of abstracts". |
| Collect / store abstracts or full text | EXCLUDED (project rule) | EXCLUDED (project rule; abstracts are publisher/author copyright) | Project scope + Crossref licensing table. |
| Local processing, analysis, figures, reports | PERMITTED | PERMITTED | As above. |
| **Redistribute record-level data (raw or processed) publicly** | **REQUIRES_REVIEW** | PERMITTED by Crossref's statements for non-abstract metadata, but **held** pending the overall publication decision | Contradiction between OpenAlex CC0 statements and the OpenAlex ToS clause on distribution (see §2.4). |
| **Publish aggregate results, tables and figures** | **REQUIRES_REVIEW** (low risk in my reading, but a human must decide) | REQUIRES_REVIEW (bundled with OpenAlex outputs) | Same contradiction; aggregates are derived from OpenAlex Data. |
| Commercial use | Stated as allowed (help pages); ToS ambiguity applies → REQUIRES_REVIEW | No restriction stated for non-abstract metadata ("you may use it for any purpose", 2020 page) | No commercial use is planned. |
| Create API key / account | NOT DONE (out of the autonomy mandate) | NOT NEEDED | Brief §1.2. |

Nothing has been published, pushed or shared.

---

## 2. OpenAlex

### 2.1 Sources consulted

| Document | Final URL | Version / date shown | Read? |
|---|---|---|---|
| OpenAlex home | https://openalex.org/ | none shown | yes (description only) |
| Terms page | https://openalex.org/terms | none shown; says "The PDFs are the canonical versions." | partially (front matter) |
| **Terms of Service (canonical PDF)** | https://openalex.org/OpenAlex_termsofservice.pdf | **"Last Revised: October 2, 2026"** (PDF metadata creation date 2026-10-02) | **yes, full text extracted locally** |
| Data licence (bucket root) | https://openalex.s3.amazonaws.com/LICENSE.txt | CC0 1.0 Universal legal code, undated | yes |
| Pricing / reuse | https://help.openalex.org/access/pricing/ | last updated December 12, 2026 | yes |
| Authentication & limits | https://help.openalex.org/api/authentication/ | last updated December 15, 2026 | yes |
| Example costs | https://help.openalex.org/access/example-costs/ | last updated December 12, 2026 | yes |
| Paging | https://help.openalex.org/api/paging/ | last updated December 15, 2026 | yes |
| Selecting fields | https://help.openalex.org/api/selecting-fields/ | last updated July 28, 2026 | yes |
| Searching | https://help.openalex.org/api/searching/ | last updated December 14, 2026 | yes |
| Work attributes | https://help.openalex.org/data/works/attributes/ | last updated December 13, 2026 | yes |
| Snapshot | https://help.openalex.org/access/snapshot/ | last updated December 13, 2026 | yes |
| Citing OpenAlex | https://help.openalex.org/how-to/citing-openalex/ | last updated August 10, 2026 | yes |
| Docs (legacy) | https://docs.openalex.org/ → 301 to https://help.openalex.org/ | — | redirect noted |
| Privacy policy | https://openalex.org/OpenAlex_privacy_policy.pdf | — | **not read** (gap; see §2.6) |

### 2.2 Access conditions
- No registration required for most features (ToS: "you generally do not need to register or create an account to use most features of the Service").
- Usage is metered in USD-denominated credits. **Without a key:** "The keyless $0.10 a day counts per network (one IPv4 address, or one IPv6 /64), and everyone on it shares it". Keyless rate: 10 requests/second.
- Costs per 1,000 calls: single entity by ID/DOI free; list + filter $0.10; search (any `.search` filter) $1; group_by on a search $1.
- Cursor paging past the first page "needs a free API key"; basic paging is limited to 10,000 results.
- Observed in API response headers on 2026-12-16: `X-RateLimit-Limit-USD: 0.1`, `X-RateLimit-Cost-USD: 0.001` for a search group_by, `0.0001` for a filter list, `0` for a DOI lookup.

### 2.3 Licence of the data
- LICENSE.txt at the snapshot bucket root: **CC0 1.0 Universal**. Section 4(c): "Affirmer disclaims responsibility for clearing rights of other persons that may apply to the Work".
- Pricing page: "Every record is released under a CC0 public-domain license, with no “personal use only” carve-out"; "Reusing the data, commercial use included."; "You may store it, index it, display it to your own users, build products on it and redistribute it"; "Attribution is welcome but not required"; "Our Terms of Service govern the service itself" … "not your reuse of that CC0 data".
- Authentication page: "Charging your own users is fine: the data is CC0, with no non-commercial carve-out and no license to buy."

### 2.4 Terms of Service (service terms, distinct from the data licence)
Relevant clauses (verbatim from the 2026-10-02 PDF):
- Licence grant: "OpenAlex hereby grants you a non-exclusive, non-transferable, freely revocable, limited license to access and use the free features of the Service, including the Database, Data, and this Site."
- **Restriction:** "Any unauthorized use, reproduction, modification, distribution or republication of the Data or Database without Impactstory's prior written consent is strictly prohibited."
- Ownership: "OpenAlex and its licensors retain ownership of the Database and all intellectual property rights of any kind related to OpenAlex, the Database, and the Service".
- Prohibited: "Use any manual or technical process to monitor or copy any of the Data for any other unauthorized purpose without our prior written consent"; "Take any action that we deem to impose or to potentially impose an unreasonable or disproportionately large load on the Service"; "Bypass any measures we take to restrict access to the Service".
- Third parties: "some third parties may restrict how Data or Publications … may be used and/or repurposed or redistributed".
- Marks: may not use OpenAlex marks to "imply any relationship with OpenAlex".
- Export: the Data "may be subject to US export control laws and regulations".

**Contradiction identified (`REQUIRES_REVIEW`).** The help pages state that the data is CC0 and that the ToS does not govern reuse; the ToS itself prohibits "unauthorized … distribution or republication of the Data" without written consent and does not mention CC0. One plausible reading is that CC0 is the "authorization", but **this audit does not resolve the conflict by assumption**. Consequences:
- Local collection and analysis proceed: this falls within the ToS licence grant ("access and use … the Database, Data") and the CC0 dedication.
- **Any public redistribution of OpenAlex-derived record-level data is blocked**, and publication of aggregate outputs is left to a human decision. Suggested resolution: ask support@openalex.org for written confirmation that CC0 governs redistribution of API-retrieved records, or rely on the snapshot LICENSE.txt after legal review.

### 2.5 Third-party content
- Abstracts are provided only as `abstract_inverted_index`; the attributes page says "OpenAlex does not ship plaintext abstracts for legal reasons". **This project never requests the field** (`select` excludes it) and a guard rejects any persisted payload containing it.
- OpenAlex search filters (`title_and_abstract.search`) match against abstract text **server-side**. We receive only the selected fields; abstract text is never transmitted to us or stored. This is documented in the methodology.
- Per-location licences describe the publications, not the metadata; they are stored as metadata only.

### 2.6 Open items
- Privacy policy PDF not read. The ToS refers to a "Personal Data in the OpenAlex Dataset" section. Author IDs are processed; author names are **not** stored in Project 1 (data minimisation). Project 2 stores author names for 100 records locally. `REQUIRES_REVIEW` before any publication of record-level author data.
- Attribution: not required; we cite OpenAlex anyway (Priem, Piwowar & Orr, 2022, arXiv:2205.01833) and state "Data from OpenAlex (openalex.org), CC0".

---

## 3. Crossref

### 3.1 Sources consulted

| Document | Final URL | Last updated (as shown) | Read? |
|---|---|---|---|
| Retrieve metadata (overview, licensing table) | https://www.crossref.org/documentation/retrieve-metadata/ | 2025-10-16 | yes |
| REST API | https://www.crossref.org/documentation/retrieve-metadata/rest-api/ | 2020-04-08 (stale) | yes |
| Access and authentication | https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/ | 2025-10-16 | yes |
| Tips for using the REST API | https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/ | 2025-10-24 | yes |
| Metadata retrieval service | https://www.crossref.org/services/metadata-retrieval/ | 2024-02-03 | yes |
| Metadata Plus | https://www.crossref.org/services/metadata-retrieval/metadata-plus/ | footer 2020-04-08 (body mentions 2027 changes) | yes |
| Abstracts best practice | https://www.crossref.org/documentation/principles-practices/best-practices/abstracts/ | 2022-05-31 | yes |
| License best practice | https://www.crossref.org/documentation/principles-practices/best-practices/license/ | 2022-06-01 | yes |
| Text and data mining | https://www.crossref.org/documentation/retrieve-metadata/text-and-data-mining/ | 2025-10-17 | yes |
| Privacy | https://www.crossref.org/operations-and-sustainability/privacy | 2024-08-13 | yes |
| metadata-retrieval-tools/ and …/rest-api/ (URLs in the brief) | — | — | **HTTP 404** |
| rest-api-metadata-license-information/ | — | — | redirects to the overview; no separate page |

### 3.2 Access conditions
- "Anyone can access the REST API, no signup or registration is required."
- Pools (access page, 2025-10-16): **Public** (no identification): DOI lookups 5 req/s, filters/queries 1 req/s, concurrency 1. **Polite** (`mailto`): 10 req/s and 3 req/s, concurrency 3. **Plus** (paid key).
- "we strongly recommend providing a `mailto` parameter in all requests" and "specify a `User-Agent` header that identifies you and your script".
- **Decision:** this project uses the **public pool** with an identifying User-Agent and **no e-mail**, because sending the owner's e-mail to a third party requires the owner's explicit consent. A `CROSSREF_MAILTO` environment variable is supported for the owner to opt in later. Requests are serialised at ≤1 req/s (well below the public limit).
- Logging: the overview says "logs are deleted after three months"; IP addresses and requests are logged for anonymous users.

### 3.3 Licence of the metadata
- Overview: "Almost all of the metadata we hold is reusable without restriction, with the exception of abstracts which are subject to publisher or author copyright." Licensing table: bibliographic metadata including references = "Facts, not subject to copyright"; Crossref-generated data = CC0; abstracts = "Copyright held by publisher or author".
- Prose qualifier: "The majority of metadata is considered to be 'facts' which are not copyrightable and are thus in the public domain (CC0)."
- REST API page (2020): "almost none of the metadata is subject to copyright, and you may use it for any purpose."
- Service page (2024): "All Crossref metadata is open and available for reuse without restriction."
- Attribution: no page read requires attribution; website content is CC BY 4.0 (covers the website, not metadata). We cite Crossref anyway.

### 3.4 Inconsistencies noted
1. "All" (2024 service page) vs "Almost all … with the exception of abstracts" (2025 overview) vs "almost none … subject to copyright" (2020). Interpreted conservatively: **abstracts excluded**; everything else treated as reusable metadata.
2. "Majority … facts" (prose) vs table classifying bibliographic metadata as facts. Fields used here (title, dates, type, authors, container title, ISSN, publisher, reference counts) are within the table's "bibliographic metadata" row.
3. No general REST API terms-of-use page was found. `REQUIRES_REVIEW` if publication is planned: confirm there are no service terms beyond the documentation.
4. Plus pool limits change on 1 Feb 2027 (not used here).

### 3.5 Third-party content
- Crossref work records **include abstracts when deposited**. The Project 2 client applies a field **whitelist** before anything is cached or written (abstract, full-text links' content and reference *lists* are not kept; only `reference-count`/`references-count`). A guard raises an error if an abstract key reaches disk.
- `link` and `license` fields describe publisher content; the project does not request or download full text.

---

## 4. Personal data and ethics
- Data subjects: authors of scholarly works (names, ORCID iDs, affiliations), already public bibliographic metadata.
- Minimisation: Project 1 stores OpenAlex author IDs and an ORCID-present flag, **no names**. Project 2 stores author names/ORCIDs for ≤100 records only because author agreement is one of the audited fields.
- No profiling of individuals; results are reported only at aggregate level (countries, institutions, fields).

## 5. Verification log
- 2026-12-16T08:20Z–08:35Z: official pages fetched (two independent fetch passes: OpenAlex, Crossref).
- 2026-12-16 ≈08:35Z: OpenAlex ToS PDF text extracted locally (8 pages, "Last Revised: October 2, 2026"). The fetch agent could not read the PDF itself; the extraction is the evidence used here.
- 2026-12-16 ≈08:38Z: live API headers recorded (cost/budget headers above).
