"""Configuration, filter construction, paging, checkpoint resume and budget guard."""

from __future__ import annotations

import copy
import tomllib

import pytest

from oa_bc import CONFIG_PATH
from oa_bc.client import (
    BudgetReserveReachedError,
    OpenAlexClient,
    collect_strategy,
    country_code_from_key,
)
from oa_bc.config import build_filter, load_config, parse_config
from oa_bc.schema import SchemaError, slim_work
from scholarly_common.http import HttpClient, RetryPolicy
from scholarly_common.io import read_jsonl


def raw_cfg():
    with CONFIG_PATH.open("rb") as fh:
        return tomllib.load(fh)


def test_real_config_loads_and_has_one_core():
    cfg = load_config(CONFIG_PATH)
    assert cfg.core.name == "core"
    assert "abstract_inverted_index" not in cfg.select
    assert cfg.scope.countries == ("BR", "CA")


def test_config_rejects_abstract_selection():
    raw = raw_cfg()
    raw["collection"]["select"].append("abstract_inverted_index")
    with pytest.raises(ValueError, match="abstract"):
        parse_config(raw)


def test_config_requires_exactly_one_core():
    raw = raw_cfg()
    for s in raw["strategies"]:
        s["role"] = "sensitivity"
    with pytest.raises(ValueError, match="core"):
        parse_config(raw)


def test_build_filter():
    cfg = load_config(CONFIG_PATH)
    f = build_filter(cfg, cfg.core)
    assert f.startswith('title_and_abstract.search:"open science" OR ')
    assert ",authorships.institutions.country_code:BR|CA," in f
    assert f.endswith("publication_year:2015-2025")
    alt = cfg.strategy("core_authorship_countries")
    assert "authorships.countries:BR" in build_filter(cfg, alt, ("BR",))
    assert build_filter(cfg, None, ("CA",)) == (
        "authorships.institutions.country_code:CA,publication_year:2015-2025")


def test_country_code_from_key():
    assert country_code_from_key("https://openalex.org/countries/BR") == "BR"
    assert country_code_from_key("ca") == "CA"


def page(ids, count, cursor=None):
    return {"meta": {"count": count, "next_cursor": cursor},
            "results": [{"id": f"https://openalex.org/W{i}", "authorships": []} for i in ids]}


def client_for(session, api_key=None, per_page=2, reserve=0.0):
    http = HttpClient(user_agent="t", session=session, sleep=lambda s: None,
                      retry=RetryPolicy(max_retries=2))
    return OpenAlexClient(http, "https://api.test", per_page=per_page, api_key=api_key,
                          budget_reserve_usd=reserve)


def test_page_paging_without_key(fake_session, response):
    session = fake_session([response(200, page([1, 2], 5)), response(200, page([3, 4], 5)),
                            response(200, page([5], 5))])
    c = client_for(session)
    pages = [p for p, _ in c.iter_pages("f", ["id"], max_records=100)]
    assert [len(p.records) for p in pages] == [2, 2, 1]
    assert [call["params"]["page"] for call in session.calls] == [1, 2, 3]
    assert all("api_key" not in call["params"] for call in session.calls)


def test_cursor_paging_with_key(fake_session, response):
    session = fake_session([response(200, page([1, 2], 3, "c2")),
                            response(200, page([3], 3, None))])
    c = client_for(session, api_key="KEY")
    pages = [p for p, _ in c.iter_pages("f", ["id"], max_records=100)]
    assert sum(len(p.records) for p in pages) == 3
    assert [call["params"]["cursor"] for call in session.calls] == ["*", "c2"]


def test_max_records_cap(fake_session, response):
    session = fake_session([response(200, page([1, 2], 10)), response(200, page([3, 4], 10))])
    pages = [p for p, _ in client_for(session).iter_pages("f", ["id"], max_records=3)]
    assert sum(len(p.records) for p in pages) == 3


def test_basic_paging_limit(fake_session, response):
    session = fake_session([response(200, page([1], 10**6))])
    c = client_for(session, per_page=10_000)
    pages = [p for p, _ in c.iter_pages("f", ["id"], max_records=10**6, start_page=2)]
    assert pages == [] and session.calls == []


def test_budget_reserve_stops_collection(fake_session, response):
    session = fake_session([response(200, page([1, 2], 6),
                                     headers={"X-RateLimit-Remaining-USD": "0.001",
                                              "X-RateLimit-Cost-USD": "0.001"}),
                            response(200, page([3, 4], 6))])
    c = client_for(session, reserve=0.01)
    it = c.iter_pages("f", ["id"], max_records=100)
    next(it)
    with pytest.raises(BudgetReserveReachedError):
        next(it)
    assert c.spent_usd == pytest.approx(0.001)


def test_collect_resumes_from_checkpoint_without_duplicates(fake_session, response, tmp_path,
                                                            timeout_error):
    first = fake_session([response(200, page([1, 2], 5)), timeout_error, timeout_error,
                          timeout_error])
    with pytest.raises(Exception, match="Giving up"):
        collect_strategy(client_for(first), "f", ["id"], tmp_path, 100)
    assert (tmp_path / "page_00001.jsonl").exists()
    second = fake_session([response(200, page([3, 4], 5)), response(200, page([5], 5))])
    manifest = collect_strategy(client_for(second), "f", ["id"], tmp_path, 100)
    assert second.calls[0]["params"]["page"] == 2  # resumed, not restarted
    ids = [r["id"] for f in sorted(tmp_path.glob("page_*.jsonl")) for r in read_jsonl(f)]
    assert len(ids) == len(set(ids)) == 5
    assert manifest["done"] and not manifest["truncated_by_cap"]


def test_checkpoint_for_other_filter_is_rejected(fake_session, response, tmp_path):
    collect_strategy(client_for(fake_session([response(200, page([1], 1))])), "f1", ["id"],
                     tmp_path, 10)
    with pytest.raises(ValueError, match="different filter"):
        collect_strategy(client_for(fake_session([])), "f2", ["id"], tmp_path, 10)


def test_slim_work_drops_abstract_and_names(load_fixture):
    work = load_fixture("openalex_works_page.json")["results"][0]
    slim = slim_work(copy.deepcopy(work))
    assert "abstract_inverted_index" not in slim
    a = slim["authorships"][0]
    assert "display_name" not in a and "raw_author_name" not in a
    assert "raw_affiliation_strings" not in a
    assert a["has_orcid"] is True


@pytest.mark.parametrize("bad", [{}, {"id": "W1"}, {"id": "https://openalex.org/W1",
                                                    "authorships": "x"}, []])
def test_invalid_records_raise(bad):
    with pytest.raises(SchemaError):
        slim_work(bad)
