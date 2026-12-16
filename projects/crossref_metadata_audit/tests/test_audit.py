"""Project 2: sampling, retrieval whitelist, comparison rules and denominators."""

from __future__ import annotations

import pandas as pd
import pytest

from cr_audit.compare import (
    compare_date,
    compare_records,
    compare_text,
    normalize_text,
    parse_date_parts,
)
from cr_audit.metrics import coverage, field_metrics
from cr_audit.pipeline import load_config, run_synthetic
from cr_audit.sample import allocate, draw_sample
from cr_audit.sources import CrossrefClient, slim_crossref
from scholarly_common.cache import JsonCache
from scholarly_common.http import HttpClient, RetryPolicy
from scholarly_common.io import scan_tree_for_excluded_content

PERIODS = [(2015, 2018), (2019, 2021), (2022, 2025)]


def frame(n=300):
    rows = []
    for i in range(n):
        rows.append({"work_id": f"W{i:04d}", "doi_original": f"https://doi.org/10.5555/x.{i}",
                     "doi": f"https://doi.org/10.5555/x.{i}" if i % 10 else None,
                     "publication_year": 2015 + i % 11, "type": "article",
                     "title": None if i % 7 == 0 else "t",
                     "country_group": ["BR only", "CA only", "BR & CA"][i % 3]})
    return pd.DataFrame(rows)


def test_allocation_sums_and_minimum():
    sizes = pd.Series({"a": 1000, "b": 10, "c": 2})
    alloc = allocate(sizes, 50)
    assert alloc.sum() == 50 and (alloc >= 1).all() and (alloc <= sizes).all()


def test_allocation_rejects_impossible_sizes():
    with pytest.raises(ValueError):
        allocate(pd.Series({"a": 2, "b": 2}), 1)
    with pytest.raises(ValueError):
        allocate(pd.Series({"a": 2}), 5)


def test_sample_is_deterministic_and_excludes_missing_doi():
    a = draw_sample(frame(), 60, seed=1, periods=PERIODS)
    b = draw_sample(frame().sample(frac=1, random_state=5), 60, seed=1, periods=PERIODS)
    assert list(a.sample["doi_norm"]) == list(b.sample["doi_norm"])  # input order irrelevant
    assert len(a.sample) == 60 and a.sample["doi_norm"].is_unique
    assert a.frame_excluded_no_doi == 30
    assert a.sample["doi_norm"].str.startswith("10.").all()


def test_sample_does_not_select_on_completeness():
    s = draw_sample(frame(3000), 100, seed=2, periods=PERIODS).sample
    works = frame(3000).set_index("work_id")
    assert works.loc[s["work_id"], "title"].isna().any()


def test_slim_crossref_drops_abstract_and_reference_list(load_fixture):
    msg = {"DOI": "10.5555/a", "title": ["T"], "abstract": "<jats:p>secret</jats:p>",
           "reference": [{"key": "r1"}], "reference-count": 1, "link": [{"URL": "x"}],
           "author": [{"given": "A", "family": "B", "affiliation": [{"name": "U"}]}]}
    slim = slim_crossref(msg)
    assert "abstract" not in slim and "reference" not in slim and "link" not in slim
    assert slim["reference-count"] == 1
    assert "affiliation" not in slim["author"][0]


def http(session):
    return HttpClient(user_agent="t", session=session, sleep=lambda s: None,
                      retry=RetryPolicy(max_retries=1))


def test_crossref_client_404_is_none_and_cached(fake_session, response, tmp_path):
    session = fake_session([response(404, {})])
    c = CrossrefClient(http(session), cache=JsonCache(tmp_path), mailto=None)
    assert c.get_work("10.5555/none") is None
    assert c.get_work("10.5555/none") is None  # from cache
    assert len(session.calls) == 1
    assert "mailto" not in session.calls[0]["params"]


def test_crossref_client_strips_abstract_before_cache(fake_session, response, tmp_path):
    payload = {"status": "ok", "message": {"DOI": "10.5555/a", "abstract": "x", "title": ["T"]}}
    c = CrossrefClient(http(fake_session([response(200, payload)])), cache=JsonCache(tmp_path))
    rec = c.get_work("10.5555/a")
    assert rec is not None and "abstract" not in rec
    assert scan_tree_for_excluded_content(tmp_path) == []


def test_crossref_invalid_payload_raises(fake_session, response):
    c = CrossrefClient(http(fake_session([response(200, {"status": "ok"})])))
    with pytest.raises(ValueError, match="message"):
        c.get_work("10.5555/a")


def test_text_normalization():
    assert normalize_text("<i>Ciência</i>  Aberta!") == "ciencia aberta"
    assert normalize_text("   ") is None
    assert compare_text("Open Science", "open science.", 0.9)[0] == "agree"
    assert compare_text("Data sharing among", "Data sharing amongst", 0.9)[0] == "near"
    assert compare_text("Alpha", "Omega", 0.9)[0] == "disagree"
    assert compare_text(None, "x", 0.9)[0] == "only_crossref"


def test_date_comparison_respects_precision():
    assert compare_date("2020-12-05", parse_date_parts({"date-parts": [[2020, 12]]}))[0] == "agree"
    assert compare_date("2021-01-10", parse_date_parts({"date-parts": [[2020, 12]]}))[0] == (
        "disagree")
    assert compare_date("2020-03-04", parse_date_parts({"date-parts": [[2020, 3, 1]]})) == (
        "disagree", 3)
    assert compare_date(None, parse_date_parts(None))[0] == "both_missing"
    assert compare_date("2020-02-31", parse_date_parts({"date-parts": [[2020]]}))[0] == (
        "only_crossref")


def test_compare_pairs(load_fixture):
    pairs = {p["doi"]: p for p in load_fixture("doi_pairs.json")}
    r1 = compare_records(pairs["10.5555/syn.p1"]["openalex"], pairs["10.5555/syn.p1"]["crossref"])
    assert r1["title_status"] == "agree" and r1["publication_date_status"] == "agree"
    assert r1["authors_names_status"] == "agree" and r1["orcids_status"] == "agree"
    assert r1["issn_status"] == "agree" and r1["issn_sets_identical"] is False
    assert r1["publisher_status"] == "agree"  # containment: "synthetic press" in "... ltd"
    assert r1["references_status"] == "not_comparable"
    r2 = compare_records(pairs["10.5555/syn.p2"]["openalex"], pairs["10.5555/syn.p2"]["crossref"])
    assert r2["title_status"] == "near"
    assert r2["publication_year_status"] == "disagree" and r2["year_diff"] == 1
    assert r2["oa_date_matches_other_crossref_date"] is True
    assert r2["authors_count_status"] == "disagree"
    assert r2["type_status"] == "agree"  # review ~ journal-article (article family)
    assert r2["issn_status"] == "only_crossref"
    assert r2["references_status"] == "only_crossref"  # 0 OpenAlex matches = absent
    r3 = compare_records(pairs["10.5555/syn.p3"]["openalex"], None)
    assert r3["found_crossref"] is False and r3["title_status"] == "record_missing"
    r4 = compare_records(pairs["10.5555/syn.p4"]["openalex"], pairs["10.5555/syn.p4"]["crossref"])
    assert r4["type_status"] == "not_comparable"
    assert r4["authors_count_status"] == "both_missing"


def test_metrics_denominators(load_fixture):
    pairs = load_fixture("doi_pairs.json")
    comp = pd.DataFrame([compare_records(p["openalex"], p["crossref"]) for p in pairs])
    cov = coverage(comp).set_index("coverage")
    assert cov.loc["found in both", "dois"] == 3 and cov.loc["OpenAlex only", "dois"] == 1
    assert cov["dois"].sum() == 4
    fm = field_metrics(comp).set_index("field")
    assert (fm["n_both_found"] == 3).all()
    assert fm.loc["title", "n_comparable"] == 3
    assert fm.loc["title", "agreement_rate"] == pytest.approx(2 / 3)
    assert fm.loc["title", "agreement_rate_lenient"] == pytest.approx(1.0)
    assert fm.loc["type", "not_comparable"] == 1 and fm.loc["type", "n_comparable"] == 2
    assert fm.loc["references", "n_comparable"] == 0
    assert pd.isna(fm.loc["references", "agreement_rate"])


def test_synthetic_audit_end_to_end(tmp_path):
    out = run_synthetic(load_config(), tmp_path)
    assert {c["coverage"]: c["dois"] for c in out["coverage"]}["found in both"] == 3
    assert scan_tree_for_excluded_content(tmp_path) == []


def test_double_escaped_markup_and_leading_article():
    assert normalize_text("&lt;b&gt;Editoras universitárias&lt;/b&gt;") == "editoras universitarias"
    assert normalize_text("The Journal of X") == normalize_text("Journal of X")


def test_subtitle_concatenation_counts_as_agreement():
    oa = {"title": "Altmetria: desafios éticos", "authorships": [], "source": None}
    cr = {"title": ["Altmetria"], "subtitle": ["desafios éticos"], "author": []}
    row = compare_records(oa, cr)
    assert row["title_status"] == "agree" and row["title_agrees_with_subtitle"] is True


@pytest.mark.parametrize("oa_name, cr_family, expected", [
    ("Jan Q’fictivo", "Qfictivo", True),  # fictitious: curly apostrophe
    ("Ana Fictiva Exemplar", "Fictiva-Exemplar", True),  # fictitious: compound, space vs hyphen
    ("Bea Lúcia Ficção‐Ficção", "Ficcao", True),  # fictitious: Unicode hyphen + accents
    ("Ánia Imaginária", "Imaginaria-Inventada", False),  # fictitious: accented, longer surname
    ("Maria Oliveira", "Li", False),  # short names never match by substring
])
def test_author_name_matching(oa_name, cr_family, expected):
    from cr_audit.compare import author_name_matches
    assert author_name_matches(oa_name, cr_family) is expected


def test_conference_types_map_to_proceedings():
    oa = {"type": "conference-paper", "authorships": [], "source": None}
    cr = {"type": "proceedings-article", "author": []}
    assert compare_records(oa, cr)["type_status"] == "agree"
    cr["type"] = "journal-article"
    assert compare_records(oa, cr)["type_status"] == "disagree"


def test_orcid_subset_flag():
    oa = {"authorships": [{"orcid": "https://orcid.org/0000-0000-0000-0001"},
                          {"orcid": "https://orcid.org/0000-0000-0000-0002"}], "source": None}
    cr = {"author": [{"family": "A", "ORCID": "http://orcid.org/0000-0000-0000-0001"},
                     {"family": "B"}]}
    row = compare_records(oa, cr)
    assert row["orcids_status"] == "disagree"
    assert row["crossref_orcids_subset_of_openalex"] is True
