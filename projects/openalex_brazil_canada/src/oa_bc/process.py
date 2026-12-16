"""Turn persisted work records into analysis tables.

Operational definitions (see RESEARCH_METHODOLOGY.md):
* A work is *associated with* country X when at least one institution linked to
  any of its authorships has ``country_code == X``. This is institutional
  affiliation, not author nationality.
* ``country_group`` partitions in-scope works into ``BR only``, ``CA only`` and
  ``BR & CA``; the three groups sum to the number of unique works.
* Per-country counts use *full counting*: a BR & CA work counts once for BR and
  once for CA, so per-country counts sum to more than the unique total.
* Institutions with a missing country code are kept, counted as
  ``n_institutions_without_country``, and never assigned a country.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from scholarly_common.doi import normalize_doi
from scholarly_common.io import read_jsonl
from scholarly_common.logs import log_event

logger = logging.getLogger(__name__)

STUDY_COUNTRIES: tuple[str, str] = ("BR", "CA")
# ISS-01 provenance columns of works.csv (set only when authorship recovery is applied).
PROVENANCE_COLUMNS: tuple[str, str] = ("authors_truncated_in_list", "authorships_complete")


@dataclass(frozen=True)
class Tables:
    works: pd.DataFrame
    work_country: pd.DataFrame
    work_institution: pd.DataFrame
    work_author: pd.DataFrame
    dedup_report: dict[str, int]


def load_raw_records(raw_dir: Path) -> list[dict[str, Any]]:
    """Read every ``page_*.jsonl`` in ``raw_dir`` in page order."""
    records: list[dict[str, Any]] = []
    for file in sorted(raw_dir.glob("page_*.jsonl")):
        records.extend(read_jsonl(file))
    return records


def deduplicate(records: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Keep the first occurrence of each work ID; report how many were dropped."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    total = 0
    for rec in records:
        total += 1
        wid = rec["id"]
        if wid in seen:
            continue
        seen.add(wid)
        unique.append(rec)
    report = {"records_read": total, "unique_works": len(unique),
              "duplicates_dropped": total - len(unique)}
    if report["duplicates_dropped"]:
        log_event(logger, "duplicates_dropped", logging.WARNING, **report)
    return unique, report


def parse_iso_date(value: Any) -> date | None:
    """Parse ``YYYY-MM-DD``; return ``None`` for missing or invalid values (never a default)."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def institution_countries(rec: dict[str, Any]) -> tuple[set[str], int, int]:
    """Return (country codes of linked institutions, n institutions, n without country)."""
    codes: set[str] = set()
    n_inst = 0
    n_missing = 0
    for a in rec.get("authorships") or []:
        for inst in a.get("institutions") or []:
            n_inst += 1
            cc = inst.get("country_code")
            if cc:
                codes.add(str(cc).upper())
            else:
                n_missing += 1
    return codes, n_inst, n_missing


def classify_country_group(codes: set[str]) -> str | None:
    """``BR only`` / ``CA only`` / ``BR & CA`` or ``None`` if neither study country."""
    br, ca = "BR" in codes, "CA" in codes
    if br and ca:
        return "BR & CA"
    if br:
        return "BR only"
    if ca:
        return "CA only"
    return None


def _work_row(rec: dict[str, Any]) -> dict[str, Any]:
    codes, n_inst, n_missing = institution_countries(rec)
    authorship_countries = {
        str(c).upper() for a in rec.get("authorships") or [] for c in (a.get("countries") or [])
    }
    pub_date = parse_iso_date(rec.get("publication_date"))
    year = rec.get("publication_year")
    oa = rec.get("open_access") or {}
    loc = rec.get("primary_location") or {}
    doi_norm = normalize_doi(rec.get("doi"))
    return {
        "work_id": rec["id"],
        "doi_original": rec.get("doi"),
        "doi": doi_norm,
        "title": rec.get("title"),
        "publication_year": year,
        "publication_date": pub_date,
        "date_invalid": rec.get("publication_date") is not None and pub_date is None,
        "date_year_mismatch": bool(pub_date and isinstance(year, int) and pub_date.year != year),
        "type": rec.get("type"),
        "cited_by_count": rec.get("cited_by_count"),
        "is_oa": oa.get("is_oa"),
        "oa_status": oa.get("oa_status"),
        "source_id": loc.get("source_id"),
        "source_name": loc.get("source_name"),
        "source_type": loc.get("source_type"),
        "n_authorships": len(rec.get("authorships") or []),
        "n_institution_links": n_inst,
        "n_institutions_without_country": n_missing,
        "institution_countries": ";".join(sorted(codes)),
        "n_institution_countries": len(codes),
        "authorship_countries": ";".join(sorted(authorship_countries)),
        "has_br": "BR" in codes,
        "has_ca": "CA" in codes,
        "country_group": classify_country_group(codes),
        "international_collaboration": len(codes) > 1,
        "countries_definition_mismatch": codes != authorship_countries,
        # ISS-01 provenance: None when the recovery step was not applied (v1, synthetic).
        "authors_truncated_in_list": rec.get("authors_truncated_in_list"),
        "authorships_complete": rec.get("authorships_complete"),
    }


def build_tables(records: Iterable[dict[str, Any]]) -> Tables:
    """Build the four analysis tables from raw (slim) work records."""
    unique, dedup_report = deduplicate(records)
    works_rows, wc_rows, wi_rows, wa_rows = [], [], [], []
    for rec in unique:
        row = _work_row(rec)
        works_rows.append(row)
        for cc in STUDY_COUNTRIES:
            if row[f"has_{cc.lower()}"]:
                wc_rows.append({"work_id": rec["id"], "country": cc,
                                "publication_year": row["publication_year"]})
        seen_inst: set[str] = set()
        for a in rec.get("authorships") or []:
            a_codes = {str(i.get("country_code")).upper()
                       for i in a.get("institutions") or [] if i.get("country_code")}
            if a.get("author_id"):
                wa_rows.append({
                    "work_id": rec["id"], "author_id": a["author_id"],
                    "author_position": a.get("author_position"),
                    "affiliated_br": "BR" in a_codes, "affiliated_ca": "CA" in a_codes,
                    "has_orcid": a.get("has_orcid"),
                })
            for inst in a.get("institutions") or []:
                iid = inst.get("id")
                if not iid or iid in seen_inst:
                    continue
                seen_inst.add(iid)
                wi_rows.append({
                    "work_id": rec["id"], "institution_id": iid,
                    "institution_name": inst.get("display_name"),
                    "country_code": inst.get("country_code"),
                    "institution_type": inst.get("type"), "ror": inst.get("ror"),
                })
    works = pd.DataFrame(works_rows)
    if not works.empty:
        works["cited_by_count"] = works["cited_by_count"].astype("Int64")
        works["publication_year"] = works["publication_year"].astype("Int64")
    return Tables(
        works=works,
        work_country=pd.DataFrame(wc_rows, columns=["work_id", "country", "publication_year"]),
        work_institution=pd.DataFrame(
            wi_rows, columns=["work_id", "institution_id", "institution_name", "country_code",
                              "institution_type", "ror"]),
        work_author=pd.DataFrame(
            wa_rows, columns=["work_id", "author_id", "author_position", "affiliated_br",
                              "affiliated_ca", "has_orcid"]),
        dedup_report=dedup_report,
    )


def quality_report(t: Tables, from_year: int, to_year: int) -> dict[str, Any]:
    """Data-quality indicators; every rate states its denominator."""
    w = t.works
    n = len(w)
    if n == 0:
        return {"n_works": 0}

    def count(mask: pd.Series) -> int:
        return int(mask.sum())

    in_period = w["publication_year"].between(from_year, to_year)
    return {
        "denominator": "unique works after deduplication",
        "n_works": n,
        **t.dedup_report,
        "missing_doi": count(w["doi"].isna()),
        "missing_title": count(w["title"].isna()),
        "missing_publication_year": count(w["publication_year"].isna()),
        "invalid_publication_date": count(w["date_invalid"]),
        "date_year_mismatch": count(w["date_year_mismatch"]),
        "outside_study_period": count(~in_period.fillna(False).astype(bool)),
        "missing_type": count(w["type"].isna()),
        "missing_cited_by_count": count(w["cited_by_count"].isna()),
        "missing_oa_status": count(w["oa_status"].isna()),
        "missing_primary_source": count(w["source_id"].isna()),
        "works_without_any_institution": count(w["n_institution_links"] == 0),
        "works_with_institution_missing_country": count(w["n_institutions_without_country"] > 0),
        "institution_links_without_country": int(w["n_institutions_without_country"].sum()),
        "out_of_scope_no_br_ca_institution": count(w["country_group"].isna()),
        "countries_definition_mismatch": count(w["countries_definition_mismatch"]),
        **({"authors_truncated_in_list": count(w["authors_truncated_in_list"].eq(True)),
            "authorships_complete_unknown": count(w["authorships_complete"].isna())}
           if "authorships_complete" in w else {}),
    }
