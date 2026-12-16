"""Aggregations for Project 1. All functions are pure and deterministic.

Every output table carries its counting rule in a ``counting`` column or the
function docstring. In-scope works are those with ``country_group`` not null.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

GROUP_ORDER = ["BR only", "CA only", "BR & CA"]
COUNTRY_LABELS = {"BR": "Brazil", "CA": "Canada"}


_TRUE = {True, "True", "true"}
_FALSE = {False, "False", "false"}


def to_bool_or_na(series: pd.Series) -> pd.Series:
    """Map booleans/'True'/'False' (e.g. after a CSV round trip) to a nullable boolean.

    Unrecognised values become <NA> rather than being coerced (``bool('False')`` is True).
    """
    def conv(v: Any) -> Any:
        if v in _TRUE:
            return True
        if v in _FALSE:
            return False
        return pd.NA
    return series.map(conv).astype("boolean")


def in_scope(works: pd.DataFrame) -> pd.DataFrame:
    """Works with at least one Brazilian or Canadian institution."""
    return works[works["country_group"].notna()]


def counts_by_year(works: pd.DataFrame, years: range) -> pd.DataFrame:
    """Per-year counts.

    Columns: ``Brazil`` and ``Canada`` (full counting), ``Brazil & Canada``
    (co-affiliated works), ``Unique works`` (each work once).
    Invariant: Brazil + Canada - (Brazil & Canada) == Unique works.
    """
    w = in_scope(works)
    out = pd.DataFrame(index=pd.Index(list(years), name="publication_year"))
    out["Brazil"] = w[w["has_br"]].groupby("publication_year").size()
    out["Canada"] = w[w["has_ca"]].groupby("publication_year").size()
    out["Brazil & Canada"] = w[w["has_br"] & w["has_ca"]].groupby("publication_year").size()
    out["Unique works"] = w.groupby("publication_year").size()
    return out.fillna(0).astype(int)


def country_totals(works: pd.DataFrame) -> pd.DataFrame:
    """Totals under the different counting rules (documented per row)."""
    w = in_scope(works)
    rows = [
        ("Unique works (BR or CA)", len(w), "each work once"),
        ("Brazil (full counting)", int(w["has_br"].sum()), "work counted if >=1 BR institution"),
        ("Canada (full counting)", int(w["has_ca"].sum()), "work counted if >=1 CA institution"),
        ("Brazil & Canada co-affiliated", int((w["has_br"] & w["has_ca"]).sum()),
         "work has >=1 BR and >=1 CA institution"),
        ("BR only", int((w["country_group"] == "BR only").sum()), "partition"),
        ("CA only", int((w["country_group"] == "CA only").sum()), "partition"),
        ("Any international collaboration", int(w["international_collaboration"].sum()),
         ">=2 distinct institution countries"),
    ]
    return pd.DataFrame(rows, columns=["measure", "works", "counting"])


def _by_country(works: pd.DataFrame, column: str) -> pd.DataFrame:
    w = in_scope(works)
    parts = []
    for cc, label in COUNTRY_LABELS.items():
        sub = w[w[f"has_{cc.lower()}"]]
        vc = sub[column].fillna("(missing)").value_counts()
        counts = vc.to_numpy(dtype=float)
        parts.append(pd.DataFrame({"country": label, column: vc.index, "works": vc.to_numpy(),
                                   "share": counts / len(sub) if len(sub) else np.nan}))
    return pd.concat(parts, ignore_index=True)


def type_distribution(works: pd.DataFrame) -> pd.DataFrame:
    """Document types per country (full counting; share denominator = country's works)."""
    return _by_country(works, "type")


def oa_status_distribution(works: pd.DataFrame) -> pd.DataFrame:
    """OpenAlex ``oa_status`` per country. Missing status is reported as ``(missing)``."""
    return _by_country(works, "oa_status")


def oa_share_by_year(works: pd.DataFrame) -> pd.DataFrame:
    """Share of works with ``is_oa`` true, per country and year.

    Denominator: works of that country/year whose ``is_oa`` is known (not null).
    """
    w = in_scope(works)
    rows = []
    for cc, label in COUNTRY_LABELS.items():
        sub = w[w[f"has_{cc.lower()}"]]
        for year, g in sub.groupby("publication_year"):
            known = to_bool_or_na(g["is_oa"]).dropna()
            rows.append({"country": label, "publication_year": int(str(year)),
                         "works": len(g), "is_oa_known": len(known),
                         "oa_share": float(known.mean()) if len(known) else np.nan})
    return pd.DataFrame(rows)


def collaboration_summary(works: pd.DataFrame) -> pd.DataFrame:
    """International collaboration per country.

    ``international`` = >=2 distinct institution countries (any partner).
    ``with_partner`` = co-affiliated with the other study country.
    Denominator = the country's works (full counting).
    """
    w = in_scope(works)
    rows = []
    for cc, label in COUNTRY_LABELS.items():
        sub = w[w[f"has_{cc.lower()}"]]
        n = len(sub)
        intl = int(sub["international_collaboration"].sum())
        both = int((sub["has_br"] & sub["has_ca"]).sum())
        rows.append({"country": label, "works": n, "international": intl,
                     "international_share": intl / n if n else np.nan,
                     "with_other_study_country": both,
                     "with_other_study_country_share": both / n if n else np.nan})
    return pd.DataFrame(rows)


def citation_summary(works: pd.DataFrame, by_year: bool = False) -> pd.DataFrame:
    """Descriptive citation statistics. Missing counts are excluded and reported.

    Citation counts are not quality indicators and are strongly dependent on
    the citation window: recent works have had less time to be cited.
    """
    w = in_scope(works)
    rows = []
    for cc, label in COUNTRY_LABELS.items():
        sub = w[w[f"has_{cc.lower()}"]]
        groups: list[tuple[Any, pd.DataFrame]] = (
            list(sub.groupby("publication_year")) if by_year else [("2015-2025", sub)]
        )
        for key, g in groups:
            c = g["cited_by_count"].dropna().astype(float)
            rows.append({
                "country": label, "period": key, "works": len(g),
                "missing_citation_count": int(g["cited_by_count"].isna().sum()),
                "median": float(c.median()) if len(c) else np.nan,
                "q1": float(c.quantile(0.25)) if len(c) else np.nan,
                "q3": float(c.quantile(0.75)) if len(c) else np.nan,
                "mean": float(c.mean()) if len(c) else np.nan,
                "share_uncited": float((c == 0).mean()) if len(c) else np.nan,
            })
    return pd.DataFrame(rows)


def top_institutions(work_institution: pd.DataFrame, works: pd.DataFrame,
                     country: str, n: int = 15) -> pd.DataFrame:
    """Institutions located in ``country`` ranked by number of in-scope works (full counting)."""
    scope_ids = set(in_scope(works)["work_id"])
    wi = work_institution[(work_institution["country_code"] == country)
                          & work_institution["work_id"].isin(scope_ids)]
    out = (wi.groupby(["institution_id", "institution_name"], dropna=False)["work_id"]
           .nunique().sort_values(ascending=False).head(n).reset_index(name="works"))
    out.insert(0, "country", COUNTRY_LABELS.get(country, country))
    return out


def entity_counts(works: pd.DataFrame, work_institution: pd.DataFrame,
                  work_author: pd.DataFrame) -> pd.DataFrame:
    """Distinct authors and institutions affiliated with each country in the corpus.

    Authors are OpenAlex author IDs (subject to disambiguation error); an author
    counts for a country if affiliated with an institution there on >=1 work.
    """
    scope_ids = set(in_scope(works)["work_id"])
    wa = work_author[work_author["work_id"].isin(scope_ids)]
    wi = work_institution[work_institution["work_id"].isin(scope_ids)]
    rows = []
    for cc, label in COUNTRY_LABELS.items():
        rows.append({
            "country": label,
            "distinct_authors": int(wa.loc[wa[f"affiliated_{cc.lower()}"], "author_id"].nunique()),
            "distinct_institutions": int(wi.loc[wi["country_code"] == cc,
                                                "institution_id"].nunique()),
        })
    return pd.DataFrame(rows)


def share_of_national_output(by_year: pd.DataFrame,
                             national: dict[str, dict[int, int]]) -> pd.DataFrame:
    """Corpus works per 10,000 works with an institution in the same country and year.

    ``national`` maps country label -> {year: total works in OpenAlex}. Both
    numerator and denominator use the same institutional-country definition.
    """
    rows = []
    for label in COUNTRY_LABELS.values():
        for year, n in by_year[label].items():
            y = int(str(year))
            denom = national.get(label, {}).get(y)
            rows.append({"country": label, "publication_year": y, "corpus_works": int(n),
                         "national_works": denom,
                         "per_10k": (n / denom * 10_000) if denom else np.nan})
    return pd.DataFrame(rows)
