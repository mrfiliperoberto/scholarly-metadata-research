# Project Log

All times are 2026-12-16 UTC (local time UTC−3). Each step lists its verification. Files cited below under `data/` and `local/`, and `reports/ISS_01_RECONCILIATION.md`: generated locally; not included in the repository.

| Time (UTC) | Step | Result | Verification |
|---|---|---|---|
| ~08:15 | Environment check | Python 3.14.6, Git 2.54.0. Target folder absent. OpenAlex and Crossref reachable (HTTP 200). | command output |
| ~08:15 | Finding: OpenAlex now meters usage | Keyless budget $0.10/day per network; the API notice suggests registering a key with the user's e-mail. **Not done** (D1). | response headers |
| 08:20–08:35 | Rights audit (OpenAlex, Crossref) | Official pages read. The OpenAlex ToS PDF ("Last Revised: October 2, 2026") was extracted locally. **Conflict found** between the CC0 statements and the ToS distribution clause, so redistribution is `REQUIRES_REVIEW`. Crossref: facts/CC0 except abstracts. | [DATA_RIGHTS_AUDIT.md](DATA_RIGHTS_AUDIT.md) |
| ~08:36 | Workspace and venv | Structure created; dependencies installed | `pip list` |
| 08:36–08:40 | Shared module, Project 1 code | HTTP/retry/cache/checkpoint/DOI/guard; client, schema, processing, analysis, figures, CLI | synthetic pipeline ran (400 records, 6 figures) |
| 08:40 | Pre-check of filter and group_by names | `authorships.institutions.country_code` valid (1 credit); DOI lookup costs $0 | headers |
| 08:40:53–08:41:45 | **Project 1 collection** | 40 pages, 3,977 records = `meta.count`, not truncated; $0.040 | `data/raw/core/manifest.json` |
| ~08:42 | Sensitivity and national-baseline counts | 9 strategies + 2 baselines; $0.0134; $0.0452 remaining | `data/raw/api_counts.json` |
| ~08:42 | Processing | 0 duplicates, 0 invalid dates, 319 without DOI | `quality_report.json` |
| 08:43 | Project 2 sample | n = 100, frame 3,658, 9 strata, seed 20261216 (first attempt failed on a wrong relative path, fixed) | `sample_meta.json` |
| 08:45 | Project 2 fetch (first pass) | OpenAlex 100/100, Crossref 93/100, 7 DataCite | `fetch_meta.json` |
| 08:45–08:48 | Tests written; ruff/mypy | 82 passed first run; lint/typing issues fixed | pytest, ruff, mypy |
| ~08:48 | Integration tests (opt-in) | 2 passed (4 real requests) | pytest output |
| ~08:49 | Inspection of real divergences | Subtitle field, double-escaped HTML, new OpenAlex conference types, organisation "authors", ORCID definition difference → rules D11–D13 and the ORCID subset flag | `docs/DECISIONS.md` |
| 08:50:15 | Crossref refetch (whitelist + `subtitle`) | 93/100 again; ~107 requests | `fetch_meta.json` |
| ~08:51 | Compare, figures; margin fix | Title agreement 97.8% (first pass 89.2%) | `field_metrics.csv` |
| ~08:55 | DOI rule verified in DOI Handbook 2025 (p. 38) | ASCII-only lowercasing (D9); 0 non-ASCII DOIs; sample unchanged (`cmp`) | test + `cmp` |
| ~09:00–09:20 | Documentation, notebooks, scripts | Notebooks executed headlessly without errors | `local/executed_notebooks/` |
| ~09:20 | Workspace audit | 0 excluded-content keys in data, 0 secret hits; hashes recorded | `local/environment_report.txt` |
| ~09:20 | Final checks | pytest 92 passed / 2 skipped; ruff clean; mypy clean | see FINAL_REVIEW_REPORT |

No commits, no `git init`, no push, no publication, no account or key creation, no e-mail sent. The `world-cup-shot-analysis` project was not opened or modified.

## ISS-01 correction (2026-12-16, UTC)
| Time | Step | Result | Evidence |
|---|---|---|---|
| ~14:16 | Independent audit identifies the 1,908 vs 1,912 cause: list responses truncate authorships at 100 | 4 works misclassified as `BR only` | audit report (conversation) |
| 14:26 | Pre-change SHA-256 of all data, outputs and Project 2 (313 files) | recorded | `local/iss01/hashes_before.txt` |
| 14:29–14:30 | `recover` run 1: official `is_authors_truncated` for 3,977 works (80 calls, $0.008); single-work fetch of 19 | 19 truncated, 0 unknown; 0/19 accepted (validator required explicit `false`; the endpoint omits the key) | `local/iss01/recover.log` |
| ~14:31 | `recover` run 2 after aligning the rule with the documentation (D21); $0 | 19/19 recovered and validated | `local/iss01/recover_run2.log` |
| ~14:31–14:34 | `process`/`analyze` → v2; reconciliation; v1 rebuild check | Canada 1,912, BR & CA 85 (= API `group_by`); v2 deterministic; v1 rebuild byte-identical | `reports/ISS_01_RECONCILIATION.md` (kept locally; public aggregate summary: `reports/ISS_01_SUMMARY.md`), `local/iss01/` |
| ~14:34–14:40 | Tests, docs, validation | 107 passed / 2 skipped; ruff, mypy clean; 0 excluded-content keys; 0 secrets; Project 2 unchanged | `local/ISS_01_COMPLETION_REPORT.md` |

No commits, no `git init`, no publication, no e-mail; keyless access only.
