# Reproducibility

## Environment of the reference run
- Windows 11 Pro, Python 3.14.6 (CPython), Git 2.54.0 (git was not used).
- Pinned packages: [../requirements.txt](../requirements.txt), from `pip freeze`. Key versions: pandas 3.1.2, numpy 2.5.5, matplotlib 3.11.2, requests 2.34.2, pytest 9.2.0, ruff 0.17.7, mypy 2.4.1.
- Query date: **2026-12-16** (UTC). Project 1 collection 08:40:53–08:41:45Z; counts ≈08:42Z; Project 2 fetch 08:45Z (first pass) and 08:50:15Z (final, after adding `subtitle`).

## Install
```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
```
(POSIX: `python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && .venv/bin/python -m pip install -e . --no-deps`.)

## Test
```powershell
.\.venv\Scripts\python.exe -m pytest                 # 107 offline tests pass; 2 integration tests skipped
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy shared/scholarly_common projects/openalex_brazil_canada/src/oa_bc projects/crossref_metadata_audit/src/cr_audit
$env:RUN_INTEGRATION="1"; .\.venv\Scripts\python.exe -m pytest tests/test_integration.py; Remove-Item Env:RUN_INTEGRATION   # 4 real calls
```

## Run
```powershell
.\scripts\run_all.ps1 -Synthetic   # offline, synthetic data only
.\scripts\run_all.ps1              # real: collect -> counts -> process -> analyze -> sample -> fetch -> compare -> notebooks
```
Equivalent individual steps:
```
python -m oa_bc.pipeline collect | counts | process | analyze | synthetic
python -m cr_audit.pipeline sample | fetch | compare | synthetic
python scripts/build_notebooks.py [--execute]
python scripts/workspace_audit.py
```

## Expected cost and duration (keyless)
About $0.055 of the shared daily keyless OpenAlex budget ($0.10/day for keyless use, as documented by OpenAlex on 2026-12-12; the pricing page updated on 2026-12-16 no longer mentions keyless usage), and about 110 Crossref requests at ≤1 req/s. Total time is around 5 minutes. If the budget guard stops a run, rerun the same command the next day: collection resumes from `checkpoint.json` and counts resume per strategy.

## What will differ on re-run
OpenAlex and Crossref are live databases, so counts, citation numbers, OA status and individual records will change. To reproduce the analysis of the reference data rather than a new collection, keep `data/raw/` and run only `process`, `analyze`, `sample` (deterministic given `works.csv`) and `compare`. The SHA-256 hashes of the processed files are in `data/processed/file_hashes.json` and `local/environment_report.txt` (generated locally; not included in the repository). **The hashes demonstrate integrity; they do not grant any right to redistribute the data.**

## Determinism
- The sample depends only on `works.csv` content, `size` and `seed` (input order is irrelevant; tested).
- All aggregation functions are pure (tested for identical outputs on identical inputs).
- Notebooks call `src/` functions; executed copies go to `local/executed_notebooks/` (generated locally; not included in the repository).
