"""End-to-end steps for Project 1 and a command-line entry point.

Usage (from the repository root, with the virtual environment active)::

    python -m oa_bc.pipeline collect     # record-level collection of the core strategy
    python -m oa_bc.pipeline counts      # sensitivity + national baselines (aggregate counts)
    python -m oa_bc.pipeline recover     # ISS-01: truncation flags + complete authorships
    python -m oa_bc.pipeline process     # build corrected (v2) analysis tables
    python -m oa_bc.pipeline process-v1  # first-version tables (Project 2 frame), no overwrite
    python -m oa_bc.pipeline analyze     # v2 tables and figures
    python -m oa_bc.pipeline synthetic   # full pipeline on synthetic data (offline)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from oa_bc import (
    CONFIG_PATH,
    DATA_DIR,
    FIGURES_V2_DIR,
    PROCESSED_V2_DIR,
    RECOVERY_DIR,
    TABLES_V2_DIR,
    analysis,
    figures,
)
from oa_bc.client import OpenAlexClient, collect_strategy, country_code_from_key, make_http_client
from oa_bc.config import StudyConfig, build_filter, load_config
from oa_bc.process import (
    PROVENANCE_COLUMNS,
    Tables,
    build_tables,
    load_raw_records,
    quality_report,
)
from oa_bc.recovery import (
    FLAGS_FILE,
    RECOVERY_FILE,
    IncompleteAuthorshipsError,
    apply_recovery,
    fetch_truncation_flags,
    recover_authorships,
)
from oa_bc.synthetic import make_records
from scholarly_common.io import read_jsonl, sha256_file, write_json, write_jsonl
from scholarly_common.logs import configure_logging, log_event

logger = logging.getLogger("oa_bc.pipeline")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def make_client(cfg: StudyConfig) -> OpenAlexClient:
    """OpenAlex client from config (API key, if any, from the environment only)."""
    return OpenAlexClient(make_http_client(cfg.api), cfg.api.base_url, cfg.api.per_page,
                          budget_reserve_usd=cfg.api.budget_reserve_usd)


# -- collection -------------------------------------------------------------------------
def run_collect(cfg: StudyConfig, data_dir: Path = DATA_DIR) -> dict[str, Any]:
    client = make_client(cfg)
    core = cfg.core
    filter_ = build_filter(cfg, core)
    log_event(logger, "collect_start", strategy=core.name, filter=filter_,
              paging="cursor" if client.api_key else "page", max_records=cfg.api.max_records)
    manifest = collect_strategy(client, filter_, list(cfg.select), data_dir / "raw" / core.name,
                                cfg.api.max_records)
    log_event(logger, "collect_done", records=manifest["records_written"],
              spent_usd=round(client.spent_usd, 4), remaining_usd=client.last_remaining_usd)
    return manifest


def _country_counts(groups: list[dict[str, Any]]) -> dict[str, int]:
    return {country_code_from_key(str(g["key"])): int(g["count"]) for g in groups}


def run_counts(cfg: StudyConfig, data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Aggregate counts for every strategy plus national baselines. Resumable per item."""
    client = make_client(cfg)
    out_path = data_dir / "raw" / "api_counts.json"
    result: dict[str, Any] = (json.loads(out_path.read_text("utf-8")) if out_path.exists()
                              else {"strategies": {}, "baselines": {}})
    for s in cfg.strategies:
        if s.name in result["strategies"]:
            continue
        filter_ = build_filter(cfg, s)
        group_field = s.country_field or cfg.scope.country_group_by_field
        total, groups = client.group_by(filter_, group_field)
        entry: dict[str, Any] = {
            "role": s.role, "description": s.description, "field": s.field,
            "expression": s.expression, "filter": filter_, "group_by": group_field,
            "query_datetime_utc": _now(), "total_unique": total,
            "by_country": {k: v for k, v in _country_counts(groups).items()
                           if k in cfg.scope.countries},
        }
        if s.year_breakdown:
            entry["by_year"] = {}
            for cc in cfg.scope.countries:
                _, yg = client.group_by(build_filter(cfg, s, (cc,)), "publication_year")
                entry["by_year"][cc] = {str(g["key"]): int(g["count"]) for g in yg}
        result["strategies"][s.name] = entry
        write_json(out_path, result)
        log_event(logger, "strategy_counted", strategy=s.name, total=total,
                  remaining_usd=client.last_remaining_usd)
    for cc in cfg.scope.countries:
        key = f"national_{cc}"
        if key in result["baselines"]:
            continue
        filter_ = build_filter(cfg, None, (cc,))
        total, yg = client.group_by(filter_, "publication_year")
        _, og = client.group_by(filter_, "open_access.oa_status")
        result["baselines"][key] = {
            "filter": filter_, "query_datetime_utc": _now(), "total": total,
            "by_year": {str(g["key"]): int(g["count"]) for g in yg},
            "by_oa_status": {str(g["key_display_name"]): int(g["count"]) for g in og},
        }
        write_json(out_path, result)
    log_event(logger, "counts_done", spent_usd=round(client.spent_usd, 4),
              remaining_usd=client.last_remaining_usd)
    return result


# -- ISS-01 authorship recovery --------------------------------------------------------
def run_recover(cfg: StudyConfig, raw_dir: Path, recovery_dir: Path) -> dict[str, Any]:
    """Read official truncation flags for every corpus work, then fetch complete
    authorship lists for the truncated ones. Never touches ``raw_dir``."""
    client = make_client(cfg)
    work_ids = list(dict.fromkeys(r["id"] for r in load_raw_records(raw_dir)))
    flags = fetch_truncation_flags(client, work_ids, recovery_dir / FLAGS_FILE)
    if flags["n_unknown"]:
        raise IncompleteAuthorshipsError(
            f"{flags['n_unknown']} work(s) returned no truncation flag; not recovering.")
    truncated = [w for w in work_ids if flags["flags"][w] is True]
    state = recover_authorships(client, truncated, recovery_dir / RECOVERY_FILE)
    summary = {"n_works": len(work_ids), "n_truncated": len(truncated),
               "n_recovered_ok": state["n_ok"], "n_not_ok": state["n_not_ok"],
               "spent_usd": round(client.spent_usd, 6),
               "remaining_usd": client.last_remaining_usd}
    log_event(logger, "recover_done", **summary)
    return summary


# -- processing -------------------------------------------------------------------------
def write_tables(t: Tables, out_dir: Path) -> dict[str, str]:
    """Write analysis tables as CSV; return {file: sha256}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name in ("works", "work_country", "work_institution", "work_author"):
        path = out_dir / f"{name}.csv"
        getattr(t, name).to_csv(path, index=False)
        hashes[path.name] = sha256_file(path)
    audit = out_dir / "authorship_recovery_audit.csv"
    if audit.exists():
        hashes[audit.name] = sha256_file(audit)
    return hashes


def run_process(cfg: StudyConfig, raw_dir: Path, out_dir: Path,
                recovery_dir: Path | None = None) -> dict[str, Any]:
    """Build tables from ``raw_dir``.

    With ``recovery_dir`` (the real corpus, ISS-01), truncated authorship lists are
    replaced by the recovered complete lists; if any truncated work lacks one, the
    audit is written and :class:`IncompleteAuthorshipsError` propagates (no tables).
    ``recovery_dir=None`` reproduces the first-version behaviour (used for synthetic
    data, whose works never exceed 100 authorships).
    """
    records = load_raw_records(raw_dir)
    if recovery_dir is not None:
        flags = json.loads((recovery_dir / FLAGS_FILE).read_text("utf-8"))["flags"]
        recovered = json.loads((recovery_dir / RECOVERY_FILE).read_text("utf-8"))["works"]
        out_dir.mkdir(parents=True, exist_ok=True)
        audit_path = out_dir / "authorship_recovery_audit.csv"
        try:
            records, audit = apply_recovery(records, flags, recovered)
        except IncompleteAuthorshipsError as exc:
            pd.DataFrame(exc.audit).to_csv(audit_path, index=False)
            log_event(logger, "process_blocked", logging.ERROR, error=str(exc))
            raise
        pd.DataFrame(audit).to_csv(audit_path, index=False)
    t = build_tables(records)
    if recovery_dir is None:
        # First-version layout, byte-identical to the original v1 tables.
        t = replace(t, works=t.works.drop(columns=list(PROVENANCE_COLUMNS), errors="ignore"))
    hashes = write_tables(t, out_dir)
    q = quality_report(t, cfg.scope.from_year, cfg.scope.to_year)
    write_json(out_dir / "quality_report.json", q)
    write_json(out_dir / "file_hashes.json", hashes)
    log_event(logger, "process_done", **{k: v for k, v in q.items() if isinstance(v, int)})
    return q


def load_tables(processed_dir: Path) -> Tables:
    works = pd.read_csv(processed_dir / "works.csv", dtype={"publication_year": "Int64",
                                                            "cited_by_count": "Int64"})
    return Tables(
        works=works,
        work_country=pd.read_csv(processed_dir / "work_country.csv"),
        work_institution=pd.read_csv(processed_dir / "work_institution.csv"),
        work_author=pd.read_csv(processed_dir / "work_author.csv"),
        dedup_report={},
    )


# -- analysis ---------------------------------------------------------------------------
def _sensitivity_table(counts: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for name, e in counts["strategies"].items():
        rows.append({"strategy": name, "role": e["role"], "Brazil": e["by_country"].get("BR"),
                     "Canada": e["by_country"].get("CA"), "unique_BR_or_CA": e["total_unique"],
                     "field": e["field"], "query_datetime_utc": e["query_datetime_utc"]})
    return pd.DataFrame(rows)


def run_analyze(cfg: StudyConfig, processed_dir: Path, tables_dir: Path, fig_dir: Path,
                counts: dict[str, Any] | None, query_date: str, synthetic: bool) -> dict[str, Any]:
    t = load_tables(processed_dir)
    years = range(cfg.scope.from_year, cfg.scope.to_year + 1)
    period = f"{cfg.scope.from_year}-{cfg.scope.to_year}"
    tables_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)
    by_year = analysis.counts_by_year(t.works, years)
    outputs: dict[str, pd.DataFrame] = {
        "counts_by_year": by_year.reset_index(),
        "country_totals": analysis.country_totals(t.works),
        "type_distribution": analysis.type_distribution(t.works),
        "oa_status_distribution": analysis.oa_status_distribution(t.works),
        "oa_share_by_year": analysis.oa_share_by_year(t.works),
        "collaboration": analysis.collaboration_summary(t.works),
        "citations_overall": analysis.citation_summary(t.works),
        "citations_by_year": analysis.citation_summary(t.works, by_year=True),
        "entity_counts": analysis.entity_counts(t.works, t.work_institution, t.work_author),
        "top_institutions": pd.concat([
            analysis.top_institutions(t.work_institution, t.works, cc) for cc in ("BR", "CA")]),
    }
    if counts:
        national = {
            analysis.COUNTRY_LABELS[cc]: {int(y): n for y, n in
                                          counts["baselines"][f"national_{cc}"]["by_year"].items()}
            for cc in ("BR", "CA") if f"national_{cc}" in counts["baselines"]
        }
        outputs["share_of_national_output"] = analysis.share_of_national_output(by_year, national)
        outputs["sensitivity"] = _sensitivity_table(counts)
    for name, df in outputs.items():
        df.to_csv(tables_dir / f"{name}.csv", index=False)

    fig_paths = [
        figures.plot_counts_by_year(by_year, fig_dir / "p1_counts_by_year.png", period,
                                    query_date, synthetic),
        figures.plot_share_bars(
            outputs["type_distribution"], "type", fig_dir / "p1_type_distribution.png",
            "Document types of core-search works, by institution country",
            "Share of the country's works (%)", period,
            "OpenAlex work types; denominator = the country's works (full counting).",
            synthetic=synthetic),
        figures.plot_share_bars(
            outputs["oa_status_distribution"], "oa_status", fig_dir / "p1_oa_status.png",
            "Open-access status (OpenAlex oa_status) of core-search works",
            "Share of the country's works (%)", period,
            "Status as computed by OpenAlex at query time; '(missing)' shown explicitly. "
            "OA status is not a measure of open-science practice.",
            order=figures.OA_ORDER, synthetic=synthetic),
        figures.plot_oa_share_by_year(outputs["oa_share_by_year"],
                                      fig_dir / "p1_oa_share_by_year.png", period, synthetic),
        figures.plot_citations_by_year(outputs["citations_by_year"],
                                       fig_dir / "p1_citations_by_year.png", period, query_date,
                                       synthetic),
        figures.plot_top_institutions(outputs["top_institutions"],
                                      fig_dir / "p1_top_institutions.png", period, synthetic),
    ]
    if counts:
        fig_paths.append(figures.plot_per_10k(outputs["share_of_national_output"],
                                              fig_dir / "p1_per_10k_national.png", period,
                                              synthetic))
        fig_paths.append(figures.plot_sensitivity(outputs["sensitivity"],
                                                  fig_dir / "p1_sensitivity.png", period,
                                                  query_date, synthetic))
    log_event(logger, "analyze_done", tables=len(outputs), figures=len(fig_paths))
    return {"tables": sorted(outputs), "figures": [str(p) for p in fig_paths]}


def run_synthetic(cfg: StudyConfig, base: Path) -> dict[str, Any]:
    """Whole pipeline on synthetic records; outputs under ``base`` (clearly labelled)."""
    raw = base / "raw"
    write_jsonl(raw / "page_00001.jsonl", make_records(400, seed=7))
    run_process(cfg, raw, base / "processed")
    return run_analyze(cfg, base / "processed", base / "tables", base / "figures", None,
                       "synthetic", synthetic=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oa_bc.pipeline", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["collect", "counts", "recover", "process", "process-v1",
                                         "analyze", "synthetic"])
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    args = parser.parse_args(argv)
    configure_logging(DATA_DIR / "pipeline_log.jsonl")
    cfg = load_config(args.config)
    core_raw = DATA_DIR / "raw" / cfg.core.name
    if args.step == "collect":
        run_collect(cfg)
    elif args.step == "counts":
        run_counts(cfg)
    elif args.step == "recover":
        print(json.dumps(run_recover(cfg, core_raw, RECOVERY_DIR), indent=2))
    elif args.step == "process":
        run_process(cfg, core_raw, PROCESSED_V2_DIR, recovery_dir=RECOVERY_DIR)
    elif args.step == "process-v1":
        # First-version tables: Project 2 samples from data/processed/works.csv.
        v1_dir = DATA_DIR / "processed"
        if (v1_dir / "works.csv").exists():
            print(f"{v1_dir / 'works.csv'} exists; not overwriting the first-version tables.")
        else:
            run_process(cfg, core_raw, v1_dir, recovery_dir=None)
    elif args.step == "analyze":
        counts_path = DATA_DIR / "raw" / "api_counts.json"
        counts = json.loads(counts_path.read_text("utf-8")) if counts_path.exists() else None
        manifest = json.loads((core_raw / "manifest.json").read_text("utf-8"))
        run_analyze(cfg, PROCESSED_V2_DIR, TABLES_V2_DIR, FIGURES_V2_DIR, counts,
                    manifest["started_at"][:10], synthetic=False)
    elif args.step == "synthetic":
        out = run_synthetic(cfg, DATA_DIR / "synthetic")
        print(json.dumps(out, indent=2))
    return 0


def iter_core_records(data_dir: Path = DATA_DIR) -> list[dict[str, Any]]:
    """Convenience for notebooks: all raw core records (slim, no abstracts)."""
    return [r for f in sorted((data_dir / "raw" / "core").glob("page_*.jsonl"))
            for r in read_jsonl(f)]


if __name__ == "__main__":
    sys.exit(main())
