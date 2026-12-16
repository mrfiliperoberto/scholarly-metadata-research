# API Reference (as used here)

Verified against official documentation on 2026-12-16; see [../DATA_RIGHTS_AUDIT.md](../DATA_RIGHTS_AUDIT.md) for URLs.

## OpenAlex (`https://api.openalex.org`)
| Use | Request | Cost per call (USD) |
|---|---|---|
| Record-level collection | `GET /works?filter=<search+filters>&select=<fields>&per_page=100&page=N` | 0.001 (search) |
| Strategy counts | `GET /works?filter=...&group_by=authorships.institutions.country_code` | 0.001 (group_by on a search) |
| Per-year counts | `GET /works?filter=...&group_by=publication_year` | 0.001 (search) / 0.0001 (no search) |
| National baselines | `GET /works?filter=authorships.institutions.country_code:BR,publication_year:2015-2025&group_by=publication_year` | 0.0001 |
| Single DOI (Project 2) | `GET /works/doi:{doi}?select=...` | 0 |

- **Without a key:** a daily budget shared per network ($0.10/day for keyless use, as documented by OpenAlex on 2026-12-12; the pricing page updated on 2026-12-16 no longer mentions keyless usage), 10 req/s, cursor paging limited to the first page, basic paging ≤10,000 results, `per_page` ≤100 supported.
- **With a key** (`OPENALEX_API_KEY`): $1/day, 30 req/s, cursor paging. The key is sent as the `api_key` parameter, redacted in logs and excluded from cache keys.
- Budget headers read by the client: `X-RateLimit-Cost-USD` and `X-RateLimit-Remaining-USD`.
- Search: `title_and_abstract.search` (stemmed; uppercase `AND`/`OR`/`NOT`; quoted phrases). Searches with more than 5 boolean operators are limited to 1 req/s.
- Code: [oa_bc/client.py](../projects/openalex_brazil_canada/src/oa_bc/client.py), [cr_audit/sources.py](../projects/crossref_metadata_audit/src/cr_audit/sources.py) (`OpenAlexDoiClient`).

## Crossref (`https://api.crossref.org`)
| Use | Request |
|---|---|
| Single DOI | `GET /works/{doi}` → `message` (whitelisted immediately) |
| Registration agency | `GET /works/{doi}/agency` → `message.agency.id` (only for DOIs not in Crossref) |

- **Public pool:** 5 req/s for DOI lookups, concurrency 1. Used here at ≤1 req/s, sequentially.
- **Polite pool:** add `mailto` (env `CROSSREF_MAILTO`), giving 10 req/s and concurrency 3. Not used (see D4).
- Errors: 404 means not found (returns `None`), 429/5xx are retried with backoff, and other 4xx fail fast.

## Shared HTTP behaviour ([scholarly_common/http.py](../shared/scholarly_common/http.py))
Timeout of 30 s. Up to 5 retries, with delays of `base × 2^attempt` capped at 60 s. `Retry-After` is honoured, but if the server asks for a wait longer than 120 s the client raises `RateLimitExhaustedError` instead of sleeping. A client-side minimum interval between requests is enforced. Invalid JSON raises `InvalidResponseError`. Every call is logged as a JSON line, with secrets redacted.
