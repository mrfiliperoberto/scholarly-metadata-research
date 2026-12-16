"""ISS-01 reconciliation: compare first-version (v1) and corrected (v2) outputs of Project 1.

Reads only persisted files; writes CSVs plus a Markdown fragment under
``reports/generated/iss01_reconciliation/``. Every number in
``reports/ISS_01_RECONCILIATION.md`` comes from this script's output.

    .\\.venv\\Scripts\\python.exe scripts/iss01_reconcile.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P1 = ROOT / "projects" / "openalex_brazil_canada"
V1_PROC, V2_PROC = P1 / "data" / "processed", P1 / "data" / "processed_v2"
V1_TAB, V2_TAB = P1 / "reports" / "generated" / "tables", P1 / "reports" / "generated" / "tables_v2"
OUT = P1 / "reports" / "generated" / "iss01_reconciliation"


def md(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |")
    return "\n".join(lines)


def before_after(v1: pd.DataFrame, v2: pd.DataFrame, keys: list[str], value: str) -> pd.DataFrame:
    m = v1[keys + [value]].merge(v2[keys + [value]], on=keys, how="outer",
                                 suffixes=("_v1", "_v2"), indicator=True)
    m["diff"] = m[f"{value}_v2"] - m[f"{value}_v1"]
    return m


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    parts: list[str] = []
    w1 = pd.read_csv(V1_PROC / "works.csv")
    w2 = pd.read_csv(V2_PROC / "works.csv")
    audit = pd.read_csv(V2_PROC / "authorship_recovery_audit.csv")

    # identity
    ident = {"v1_works": len(w1), "v2_works": len(w2),
             "same_id_set": set(w1.work_id) == set(w2.work_id),
             "same_order": list(w1.work_id) == list(w2.work_id),
             "v2_unique_ids": bool(w2.work_id.is_unique)}
    parts.append("## Identity\n\n" + md(pd.DataFrame([ident])))

    # recovery
    rec = audit[["work_id", "publication_year", "n_authorships_list", "n_authorships_single",
                 "n_authorships_recovered", "list_prefix_matches", "recovery_status",
                 "country_group_list", "country_group_full", "classification_changed"]]
    rec.to_csv(OUT / "recovery_summary.csv", index=False)
    parts.append("## Recovery (works flagged is_authors_truncated in the list response)\n\n"
                 + md(rec) + f"\n\nTotal authorships recovered beyond the list response: "
                 f"{int(audit.n_authorships_recovered.sum())} "
                 f"(list {int(audit.n_authorships_list.sum())} -> single "
                 f"{int(audit.n_authorships_single.sum())}).")

    # per-column changes in works.csv
    a, b = w1.set_index("work_id"), w2.set_index("work_id").loc[w1.work_id]
    rows = []
    for c in a.columns:
        changed = ~((a[c] == b[c]) | (a[c].isna() & b[c].isna()))
        rows.append({"column": c, "rows_changed": int(changed.sum()),
                     "work_ids": ";".join(x.rsplit("/", 1)[-1] for x in a.index[changed])
                     if 0 < changed.sum() <= 25 else ""})
    colchg = pd.DataFrame(rows)
    colchg.to_csv(OUT / "works_column_changes.csv", index=False)
    parts.append("## works.csv: rows changed per column (v1 columns)\n\n" + md(colchg))

    changed = w1.merge(w2, on="work_id", suffixes=("_v1", "_v2"))
    changed = changed[changed.country_group_v1 != changed.country_group_v2][
        ["work_id", "publication_year_v1", "country_group_v1", "country_group_v2"]]
    changed.to_csv(OUT / "classification_changes.csv", index=False)
    parts.append("## Works whose country group changed\n\n" + md(changed))

    # every generated table: equal or not
    eq_rows = []
    for f in sorted(V1_TAB.glob("*.csv")):
        t1, t2 = pd.read_csv(f), pd.read_csv(V2_TAB / f.name)
        same = t1.shape == t2.shape and t1.equals(t2)
        eq_rows.append({"table": f.name, "v1_shape": str(t1.shape), "v2_shape": str(t2.shape),
                        "identical": same})
    eq = pd.DataFrame(eq_rows)
    eq.to_csv(OUT / "table_equality.csv", index=False)
    parts.append("## Generated tables: identical in v1 and v2?\n\n" + md(eq))

    def tab(name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        return pd.read_csv(V1_TAB / name), pd.read_csv(V2_TAB / name)

    t1, t2 = tab("country_totals.csv")
    ct = before_after(t1, t2, ["measure"], "works").drop(columns="_merge")
    parts.append("## Country totals\n\n" + md(ct))

    t1, t2 = tab("counts_by_year.csv")
    cy = t1.merge(t2, on="publication_year", suffixes=("_v1", "_v2")).set_index(
        "publication_year")
    cy = cy[[c for pair in zip(sorted(c for c in cy if c.endswith("_v1")),
                               sorted(c for c in cy if c.endswith("_v2")), strict=True)
             for c in pair]]
    diff_years = cy[(cy.filter(like="_v1").to_numpy() != cy.filter(like="_v2").to_numpy())
                    .any(axis=1)]
    parts.append("## Counts by year: years with any difference\n\n"
                 + md(diff_years.reset_index()))

    t1, t2 = tab("share_of_national_output.csv")
    sn = before_after(t1, t2, ["country", "publication_year"], "per_10k").drop(columns="_merge")
    sn[["per_10k_v1", "per_10k_v2", "diff"]] = sn[["per_10k_v1", "per_10k_v2", "diff"]].round(3)
    sn.to_csv(OUT / "per_10k_before_after.csv", index=False)
    parts.append("## Per 10,000 works (all country-years)\n\n" + md(sn))

    for name, value, keys in [("collaboration.csv", None, ["country"]),
                              ("entity_counts.csv", None, ["country"])]:
        t1, t2 = tab(name)
        m = t1.merge(t2, on=keys, suffixes=("_v1", "_v2"))
        num = [c for c in t1.columns if c not in keys]
        for c in num:
            if c.endswith("share"):
                m[f"{c}_v1"] = m[f"{c}_v1"].round(4)
                m[f"{c}_v2"] = m[f"{c}_v2"].round(4)
        m = m[keys + [f"{c}_{s}" for c in num for s in ("v1", "v2")]]
        _ = value
        parts.append(f"## {name}\n\n" + md(m))

    t1, t2 = tab("top_institutions.csv")
    t1["rank"] = t1.groupby("country").cumcount() + 1
    t2["rank"] = t2.groupby("country").cumcount() + 1
    ti = t1.merge(t2, on=["country", "institution_id"], how="outer", suffixes=("_v1", "_v2"))
    ti = ti[["country", "institution_name_v1", "institution_name_v2", "works_v1", "works_v2",
             "rank_v1", "rank_v2"]]
    ti_changed = ti[(ti.works_v1 != ti.works_v2) | (ti.rank_v1 != ti.rank_v2)]
    ti.to_csv(OUT / "top_institutions_before_after.csv", index=False)
    parts.append("## Top-15 institutions: rows whose works or rank changed\n\n"
                 + (md(ti_changed) if len(ti_changed) else "_No change in works or rank._"))

    for name, keys in (("type_distribution.csv", ["country", "type"]),
                       ("oa_status_distribution.csv", ["country", "oa_status"]),
                       ("oa_share_by_year.csv", ["country", "publication_year"]),
                       ("citations_overall.csv", ["country", "period"]),
                       ("citations_by_year.csv", ["country", "period"])):
        t1, t2 = tab(name)
        num = [c for c in t1.columns if c not in keys]
        m = t1.merge(t2, on=keys, suffixes=("_v1", "_v2"), how="outer")
        mask = pd.Series(False, index=m.index)
        for c in num:
            one_side = m[f"{c}_v1"].isna() ^ m[f"{c}_v2"].isna()  # row only in v1 or v2
            mask |= one_side | ((m[f"{c}_v1"] - m[f"{c}_v2"]).abs() > 1e-12)
        sub = m[mask]
        cols = keys + [f"{c}_{s}" for c in num for s in ("v1", "v2")]
        sub = sub[cols].round(4)
        parts.append(f"## {name}: rows with any difference ({len(sub)})\n\n"
                     + (md(sub) if len(sub) else "_None._"))

    q1 = json.loads((V1_PROC / "quality_report.json").read_text("utf-8"))
    q2 = json.loads((V2_PROC / "quality_report.json").read_text("utf-8"))
    qrows = [{"indicator": k, "v1": q1.get(k), "v2": q2.get(k)}
             for k in sorted(set(q1) | set(q2)) if q1.get(k) != q2.get(k)]
    parts.append("## quality_report.json: indicators that differ\n\n" + md(pd.DataFrame(qrows)))

    text = "\n\n".join(parts) + "\n"
    (OUT / "reconciliation_tables.md").write_text(text, "utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
