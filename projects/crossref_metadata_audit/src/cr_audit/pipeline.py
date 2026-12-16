"""End-to-end steps for Project 2 and a command-line entry point.

    python -m cr_audit.pipeline sample     # draw the stratified DOI sample from Project 1
    python -m cr_audit.pipeline fetch      # retrieve each DOI from OpenAlex and Crossref (cached)
    python -m cr_audit.pipeline compare    # field comparison, metrics, figures
    python -m cr_audit.pipeline synthetic  # offline run on synthetic fixtures
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from cr_audit import CONFIG_PATH, DATA_DIR, FIGURES_DIR, PROJECT_DIR, REPORTS_DIR
from cr_audit.compare import FIELDS, compare_records
from cr_audit.metrics import coverage, field_metrics, status_table
from cr_audit.sample import draw_sample
from cr_audit.sources import CrossrefClient, OpenAlexDoiClient
from scholarly_common.cache import JsonCache
from scholarly_common.http import HttpClient, RetryPolicy
from scholarly_common.io import read_jsonl, sha256_file, write_json, write_jsonl
from scholarly_common.logs import configure_logging, log_event
from scholarly_common.plotting import PALETTE, finalize, save

logger = logging.getLogger("cr_audit.pipeline")
SOURCE = "OpenAlex API (CC0) and Crossref REST API (metadata: facts/CC0); analysis by the author"


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    with path.open("rb") as fh:
        return tomllib.load(fh)


def _http(section: dict[str, Any]) -> HttpClient:
    return HttpClient(
        user_agent=section["user_agent"], timeout_seconds=section["timeout_seconds"],
        retry=RetryPolicy(section["max_retries"], section["backoff_base_seconds"],
                          section["backoff_max_seconds"], section["max_wait_seconds"]),
        min_interval_seconds=section["min_interval_seconds"])


def run_sample(cfg: dict[str, Any], data_dir: Path = DATA_DIR) -> pd.DataFrame:
    s = cfg["sample"]
    works_csv = (PROJECT_DIR / "config" / s["source_works_csv"]).resolve()
    works = pd.read_csv(works_csv, dtype={"publication_year": "Int64"})
    res = draw_sample(works, int(s["size"]), int(s["seed"]),
                      [tuple(p) for p in s["periods"]])
    out = data_dir / "processed"
    out.mkdir(parents=True, exist_ok=True)
    res.sample.to_csv(out / "sample.csv", index=False)
    res.allocation.to_csv(out / "sample_allocation.csv", index=False)
    write_json(out / "sample_meta.json", {
        "drawn_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "seed": s["seed"], "size": s["size"], "frame_size": res.frame_size,
        "frame_excluded_no_doi": res.frame_excluded_no_doi,
        "source_works_csv_sha256": sha256_file(works_csv),
    })
    log_event(logger, "sample_drawn", n=len(res.sample), frame=res.frame_size)
    return res.sample


def run_fetch(cfg: dict[str, Any], data_dir: Path = DATA_DIR) -> dict[str, int]:
    sample = pd.read_csv(data_dir / "processed" / "sample.csv")
    cache_dir = data_dir / "raw" / "cache"
    cr = CrossrefClient(_http(cfg["crossref"]), cfg["crossref"]["base_url"],
                        JsonCache(cache_dir / "crossref"))
    oa = OpenAlexDoiClient(_http(cfg["openalex"]), cfg["openalex"]["base_url"],
                           list(cfg["openalex"]["select"]), JsonCache(cache_dir / "openalex"))
    oa_rows, cr_rows = [], []
    for doi in sample["doi_norm"]:
        oa_rec = oa.get_work(doi)
        cr_rec = cr.get_work(doi)
        agency = cr.get_agency(doi) if cr_rec is None else "crossref"
        oa_rows.append({"doi": doi, "record": oa_rec})
        cr_rows.append({"doi": doi, "record": cr_rec, "agency": agency})
    write_jsonl(data_dir / "raw" / "openalex_records.jsonl", oa_rows)
    write_jsonl(data_dir / "raw" / "crossref_records.jsonl", cr_rows)
    stats = {"dois": len(sample),
             "openalex_found": sum(r["record"] is not None for r in oa_rows),
             "crossref_found": sum(r["record"] is not None for r in cr_rows),
             "crossref_http_requests": cr.http.request_count,
             "openalex_http_requests": oa.http.request_count}
    write_json(data_dir / "raw" / "fetch_meta.json", {
        **stats, "fetched_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "crossref_pool": "polite" if cr.mailto else "public"})
    log_event(logger, "fetch_done", **stats)
    return stats


def build_comparison(oa_rows: list[dict[str, Any]], cr_rows: list[dict[str, Any]],
                     sample: pd.DataFrame, threshold: float) -> pd.DataFrame:
    oa_by = {r["doi"]: r["record"] for r in oa_rows}
    cr_by = {r["doi"]: r for r in cr_rows}
    rows = []
    for _, s in sample.iterrows():
        doi = s["doi_norm"]
        row = {"doi": doi, "stratum": s["stratum"], "country_group": s["country_group"],
               "period": s["period"], "crossref_agency": cr_by.get(doi, {}).get("agency")}
        row.update(compare_records(oa_by.get(doi), cr_by.get(doi, {}).get("record"), threshold))
        rows.append(row)
    return pd.DataFrame(rows)


def plot_completeness(fm: pd.DataFrame, path: Path, n: int, synthetic: bool) -> Path:
    d = fm.set_index("field")[["completeness_openalex", "completeness_crossref"]] * 100
    d.columns = ["OpenAlex", "Crossref"]
    fig, ax = plt.subplots(figsize=(8, 6))
    d.iloc[::-1].plot.barh(ax=ax, color=[PALETTE["OpenAlex"], PALETTE["Crossref"]])
    ax.set_title("Field completeness for the same DOIs, OpenAlex vs Crossref")
    ax.set_xlabel("Records with the field present (%)")
    ax.set_ylabel("Field")
    ax.set_xlim(0, 100)
    ax.grid(axis="x", alpha=0.3)
    ax.legend(title="Source")
    finalize(fig, source=SOURCE, period="sample of works published 2015-2025",
             synthetic=synthetic,
             note=(f"Denominator: DOIs found in both sources (n={n}). 'references' = OpenAlex "
                   "matched referenced works vs Crossref deposited references (not equivalent). "
                   "Completeness is not quality."))
    fig.subplots_adjust(left=0.22)
    return save(fig, path)


def plot_agreement(fm: pd.DataFrame, path: Path, synthetic: bool) -> Path:
    d = fm[fm["n_comparable"] > 0].set_index("field")
    fig, ax = plt.subplots(figsize=(8, 6))
    agree = d["agree"] / d["n_comparable"] * 100
    near = d["near"] / d["n_comparable"] * 100
    dis = d["disagree"] / d["n_comparable"] * 100
    idx = list(d.index)[::-1]
    ax.barh(idx, agree[idx], color="#4d9221", label="agree")
    ax.barh(idx, near[idx], left=agree[idx], color="#c7e9c0", label="near match")
    ax.barh(idx, dis[idx], left=(agree + near)[idx], color="#c51b7d", label="differ")
    for i, f in enumerate(idx):
        ax.text(101, i, f"n={int(d.loc[f, 'n_comparable'])}", va="center", fontsize=8)
    ax.set_xlim(0, 140)
    ax.set_title("Agreement between OpenAlex and Crossref where both have the field")
    ax.set_xlabel("Share of comparable records (%)")
    ax.set_ylabel("Field")
    ax.legend(loc="center right", fontsize=8)
    finalize(fig, source=SOURCE, period="sample of works published 2015-2025",
             synthetic=synthetic,
             note=("Denominator per field = records with the field in both sources and comparable "
                   "(n shown). A difference is not necessarily an error in either source."))
    fig.subplots_adjust(left=0.22)
    return save(fig, path)


def run_compare(cfg: dict[str, Any], data_dir: Path, tables_dir: Path, fig_dir: Path,
                synthetic: bool = False) -> dict[str, Any]:
    sample = pd.read_csv(data_dir / "processed" / "sample.csv")
    oa_rows = list(read_jsonl(data_dir / "raw" / "openalex_records.jsonl"))
    cr_rows = list(read_jsonl(data_dir / "raw" / "crossref_records.jsonl"))
    comp = build_comparison(oa_rows, cr_rows, sample, cfg["comparison"]["near_match_threshold"])
    (data_dir / "processed").mkdir(parents=True, exist_ok=True)
    comp.to_csv(data_dir / "processed" / "comparison.csv", index=False)
    tables_dir.mkdir(parents=True, exist_ok=True)
    cov, fm, st = coverage(comp), field_metrics(comp), status_table(comp)
    cov.to_csv(tables_dir / "coverage.csv", index=False)
    fm.to_csv(tables_dir / "field_metrics.csv", index=False)
    st.to_csv(tables_dir / "status_counts.csv")
    both = comp[comp["found_openalex"] & comp["found_crossref"]]
    pd.crosstab(both["openalex_type"], both["crossref_type"]).to_csv(
        tables_dir / "type_crosstab.csv")
    div_cols = ["doi", "title_status", "title_similarity", "publication_year_status", "year_diff",
                "publication_date_status", "date_diff_days", "crossref_date_precision",
                "oa_date_matches_other_crossref_date", "authors_count_status",
                "n_authors_openalex", "n_authors_crossref", "authors_names_status",
                "author_positions_matched_share", "journal_status", "openalex_source_type",
                "type_status", "openalex_type", "crossref_type"]
    mask = (both[[f"{f}_status" for f in FIELDS if f != "references"]]
            .isin({"disagree", "near"}).any(axis=1))
    both.loc[mask, div_cols].to_csv(tables_dir / "divergences.csv", index=False)
    figs = [plot_completeness(fm, fig_dir / "p2_completeness.png", len(both), synthetic),
            plot_agreement(fm, fig_dir / "p2_agreement.png", synthetic)]
    log_event(logger, "compare_done", dois=len(comp), both=len(both))
    return {"coverage": cov.to_dict("records"), "figures": [str(f) for f in figs]}


def run_synthetic(cfg: dict[str, Any], base: Path) -> dict[str, Any]:
    """Offline run on the synthetic fixtures in shared/synthetic_fixtures."""
    fixtures = PROJECT_DIR.parents[1] / "shared" / "synthetic_fixtures"
    pairs = json.loads((fixtures / "doi_pairs.json").read_text("utf-8"))
    sample = pd.DataFrame([{"doi_norm": p["doi"], "stratum": "SYNTHETIC",
                            "country_group": "SYNTHETIC", "period": "SYNTHETIC"} for p in pairs])
    (base / "processed").mkdir(parents=True, exist_ok=True)
    sample.to_csv(base / "processed" / "sample.csv", index=False)
    write_jsonl(base / "raw" / "openalex_records.jsonl",
                [{"doi": p["doi"], "record": p["openalex"]} for p in pairs])
    write_jsonl(base / "raw" / "crossref_records.jsonl",
                [{"doi": p["doi"], "record": p["crossref"], "agency": p.get("agency")}
                 for p in pairs])
    return run_compare(cfg, base, base / "tables", base / "figures", synthetic=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cr_audit.pipeline", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["sample", "fetch", "compare", "synthetic"])
    args = parser.parse_args(argv)
    configure_logging(DATA_DIR / "pipeline_log.jsonl")
    cfg = load_config()
    if args.step == "sample":
        run_sample(cfg)
    elif args.step == "fetch":
        run_fetch(cfg)
    elif args.step == "compare":
        out = run_compare(cfg, DATA_DIR, REPORTS_DIR / "generated" / "tables", FIGURES_DIR)
        print(json.dumps(out, indent=2))
    else:
        print(json.dumps(run_synthetic(cfg, DATA_DIR / "synthetic"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
