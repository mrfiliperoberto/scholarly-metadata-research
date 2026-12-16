"""Processing and aggregation: countries, dedup, dates, unique counts, determinism."""

from __future__ import annotations

import pandas as pd
import pytest

from oa_bc import CONFIG_PATH, analysis
from oa_bc.config import load_config
from oa_bc.pipeline import run_synthetic
from oa_bc.process import build_tables, classify_country_group, parse_iso_date, quality_report
from oa_bc.schema import slim_work
from oa_bc.synthetic import make_records
from scholarly_common.io import scan_tree_for_excluded_content


@pytest.fixture
def records(load_fixture):
    return [slim_work(w) for w in load_fixture("openalex_works_page.json")["results"]]


def test_country_classification(records):
    t = build_tables(records)
    w = t.works.set_index("work_id")
    assert w.loc["https://openalex.org/WSYN000001", "country_group"] == "BR & CA"
    assert w.loc["https://openalex.org/WSYN000002", "country_group"] == "BR only"
    assert w.loc["https://openalex.org/WSYN000003", "country_group"] == "CA only"


def test_affiliation_without_country_is_counted_not_assigned(records):
    w = build_tables(records).works.set_index("work_id")
    row = w.loc["https://openalex.org/WSYN000001"]
    assert row["n_institutions_without_country"] == 1
    assert row["institution_countries"] == "BR;CA"


def test_multiple_institutions_per_author(records):
    t = build_tables(records)
    insts = t.work_institution[t.work_institution["work_id"] == "https://openalex.org/WSYN000001"]
    assert len(insts) == 3


def test_authorship_countries_vs_institution_countries(records):
    w = build_tables(records).works.set_index("work_id")
    # WSYN000003: authorship countries include US with no US institution -> mismatch flagged
    assert w.loc["https://openalex.org/WSYN000003", "countries_definition_mismatch"]
    assert not w.loc["https://openalex.org/WSYN000003", "international_collaboration"]


def test_duplicates_removed(records):
    t = build_tables(records + records[:2])
    assert len(t.works) == 3
    assert t.dedup_report == {"records_read": 5, "unique_works": 3, "duplicates_dropped": 2}


def test_dates():
    assert parse_iso_date("2021-02-30") is None
    assert parse_iso_date(None) is None
    assert str(parse_iso_date("2020-01-31")) == "2020-01-31"


def test_invalid_and_mismatched_dates_flagged(records):
    w = build_tables(records).works.set_index("work_id")
    assert w.loc["https://openalex.org/WSYN000002", "date_invalid"]
    assert pd.isna(w.loc["https://openalex.org/WSYN000002", "publication_date"])
    assert w.loc["https://openalex.org/WSYN000003", "date_year_mismatch"]


def test_missing_values_not_zero(records):
    t = build_tables(records)
    w = t.works.set_index("work_id")
    assert pd.isna(w.loc["https://openalex.org/WSYN000002", "cited_by_count"])
    q = quality_report(t, 2015, 2025)
    assert q["missing_cited_by_count"] == 1 and q["missing_doi"] == 1
    cit = analysis.citation_summary(t.works)
    br = cit[cit["country"] == "Brazil"].iloc[0]
    assert br["missing_citation_count"] == 1
    assert br["median"] == 4.0  # the missing value is excluded, not treated as 0


@pytest.mark.parametrize("codes, group", [({"BR"}, "BR only"), ({"CA", "US"}, "CA only"),
                                          ({"BR", "CA", "US"}, "BR & CA"), ({"US"}, None),
                                          (set(), None)])
def test_classify_country_group(codes, group):
    assert classify_country_group(codes) == group


def test_unique_count_invariant_on_synthetic():
    t = build_tables(make_records(500, seed=3))
    by_year = analysis.counts_by_year(t.works, range(2015, 2026))
    assert (by_year["Brazil"] + by_year["Canada"] - by_year["Brazil & Canada"]
            == by_year["Unique works"]).all()
    assert by_year["Unique works"].sum() == len(analysis.in_scope(t.works))
    totals = analysis.country_totals(t.works).set_index("measure")["works"]
    assert (totals["BR only"] + totals["CA only"] + totals["Brazil & Canada co-affiliated"]
            == totals["Unique works (BR or CA)"])


def test_oa_share_denominator_excludes_unknown():
    works = pd.DataFrame({
        "work_id": ["a", "b", "c"], "country_group": ["BR only"] * 3,
        "has_br": [True] * 3, "has_ca": [False] * 3, "publication_year": [2020] * 3,
        "is_oa": ["True", "False", None],
    })
    oa = analysis.oa_share_by_year(works)
    row = oa[oa["country"] == "Brazil"].iloc[0]
    assert row["is_oa_known"] == 2 and row["oa_share"] == 0.5


def test_to_bool_handles_strings():
    s = analysis.to_bool_or_na(pd.Series(["False", "True", None, "garbage", True]))
    assert s.tolist()[:2] == [False, True]
    assert s.isna().tolist() == [False, False, True, True, False]


def test_deterministic_outputs():
    a = analysis.counts_by_year(build_tables(make_records(200, seed=9)).works, range(2015, 2026))
    b = analysis.counts_by_year(build_tables(make_records(200, seed=9)).works, range(2015, 2026))
    pd.testing.assert_frame_equal(a, b)


def test_synthetic_pipeline_end_to_end(tmp_path):
    out = run_synthetic(load_config(CONFIG_PATH), tmp_path)
    assert len(out["figures"]) == 6
    assert scan_tree_for_excluded_content(tmp_path) == []
    assert (tmp_path / "tables" / "counts_by_year.csv").exists()
