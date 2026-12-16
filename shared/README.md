# shared/

## `scholarly_common/` (installed as a package via the root `pyproject.toml`)
| Module | Purpose |
|---|---|
| `http.py` | `HttpClient`: timeouts, minimum interval, retries with capped exponential backoff, `Retry-After`, typed errors (`NotFoundError`, `InvalidResponseError`, `RateLimitExhaustedError`, `RetriesExhaustedError`), secret redaction in logs |
| `cache.py` | on-disk JSON cache; keys exclude secrets; refuses excluded content |
| `checkpoint.py` | atomic JSON checkpoints for resumable collection |
| `doi.py` | DOI normalisation (prefixes, whitespace, ASCII-only lowercasing, validation) |
| `io.py` | JSONL/JSON helpers, SHA-256, the **excluded-content guard** (abstracts and full text), tree scan |
| `logs.py` | JSON-lines logging and parameter redaction |
| `plotting.py` | figure footer (source, period, note) and the **SYNTHETIC DATA** watermark |

## `synthetic_fixtures/`
Hand-written **synthetic** records used by the tests. They are not real data.
- `openalex_works_page.json`: a fake `/works` response. It deliberately contains `abstract_inverted_index`, to test that the field is dropped. It also covers a missing DOI, an invalid date (`2021-02-30`), a year/date mismatch, an institution without a country, a co-affiliated work and multiple institutions per author.
- `doi_pairs.json`: OpenAlex/Crossref pairs covering agreement, near-match titles with markup, partial dates, author-count differences, a DataCite DOI missing from Crossref, and unmappable types.
