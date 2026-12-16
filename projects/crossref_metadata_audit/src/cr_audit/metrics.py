"""Aggregate metrics with explicit denominators."""

from __future__ import annotations

import pandas as pd

from cr_audit.compare import FIELDS

PRESENT_OA = {"agree", "near", "disagree", "only_openalex", "not_comparable"}
PRESENT_CR = {"agree", "near", "disagree", "only_crossref", "not_comparable"}
BOTH_PRESENT = {"agree", "near", "disagree", "not_comparable"}


def coverage(comparison: pd.DataFrame) -> pd.DataFrame:
    """Record-level coverage. Denominator: all sampled DOIs."""
    n = len(comparison)
    oa, cr = comparison["found_openalex"], comparison["found_crossref"]
    rows = [("found in both", int((oa & cr).sum())),
            ("OpenAlex only", int((oa & ~cr).sum())),
            ("Crossref only", int((~oa & cr).sum())),
            ("neither", int((~oa & ~cr).sum()))]
    out = pd.DataFrame(rows, columns=["coverage", "dois"])
    out["share"] = out["dois"] / n if n else float("nan")
    out["denominator"] = f"all sampled DOIs (n={n})"
    return out


def field_metrics(comparison: pd.DataFrame) -> pd.DataFrame:
    """Per-field completeness and agreement.

    Denominators:
      * completeness_* : DOIs found in both sources (n_both)
      * agreement/divergence : DOIs where the field is present in both sources and
        comparable (n_comparable). ``near`` counts as divergence in ``agreement_rate``
        (strict) and as agreement in ``agreement_rate_lenient``.
    """
    both = comparison[comparison["found_openalex"] & comparison["found_crossref"]]
    n_both = len(both)
    rows = []
    for f in FIELDS:
        s = both[f"{f}_status"]
        n_cmp = int(s.isin({"agree", "near", "disagree"}).sum())
        agree, near = int((s == "agree").sum()), int((s == "near").sum())
        rows.append({
            "field": f, "n_both_found": n_both,
            "completeness_openalex": s.isin(PRESENT_OA).sum() / n_both if n_both else None,
            "completeness_crossref": s.isin(PRESENT_CR).sum() / n_both if n_both else None,
            "missing_openalex": int(s.isin({"only_crossref", "both_missing"}).sum()),
            "missing_crossref": int(s.isin({"only_openalex", "both_missing"}).sum()),
            "both_missing": int((s == "both_missing").sum()),
            "not_comparable": int((s == "not_comparable").sum()),
            "n_comparable": n_cmp, "agree": agree, "near": near,
            "disagree": int((s == "disagree").sum()),
            "agreement_rate": agree / n_cmp if n_cmp else None,
            "agreement_rate_lenient": (agree + near) / n_cmp if n_cmp else None,
            "divergence_rate": (n_cmp - agree) / n_cmp if n_cmp else None,
        })
    return pd.DataFrame(rows)


def status_table(comparison: pd.DataFrame) -> pd.DataFrame:
    """Counts of every status per field (all sampled DOIs)."""
    long = comparison.melt(value_vars=[f"{f}_status" for f in FIELDS], var_name="field",
                           value_name="status")
    long["field"] = long["field"].str.removesuffix("_status")
    return long.groupby(["field", "status"]).size().unstack(fill_value=0)
