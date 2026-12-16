"""DOI normalisation, the excluded-content guard, cache and checkpoint."""

from __future__ import annotations

import pytest

from scholarly_common.cache import JsonCache, cache_key
from scholarly_common.checkpoint import Checkpoint
from scholarly_common.doi import is_valid_doi, normalize_doi
from scholarly_common.io import (
    ExcludedContentError,
    find_excluded_keys,
    read_jsonl,
    scan_tree_for_excluded_content,
    write_json,
    write_jsonl,
)


@pytest.mark.parametrize("raw, expected", [
    ("https://doi.org/10.1234/ABC.def", "10.1234/abc.def"),
    ("http://dx.doi.org/10.1234/x", "10.1234/x"),
    ("https://dx.doi.org/10.1234/x", "10.1234/x"),
    ("  doi:10.1234/X Y ", "10.1234/xy"),
    ("10.1000/182", "10.1000/182"),
    ("HTTPS://DOI.ORG/10.5555/A%2FB", "10.5555/a%2fb"),  # percent-encoding preserved
])
def test_normalize_doi(raw, expected):
    assert normalize_doi(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "not a doi", "11.1234/x", "10.12/x",
                                 "https://example.org/10.1234/x", "10.1234/"])
def test_invalid_doi_returns_none(raw):
    assert normalize_doi(raw) is None
    assert not is_valid_doi(raw)


def test_only_ascii_letters_are_lowercased():
    # DOI Handbook: case-insensitive only within the Basic Latin block
    assert normalize_doi("10.1234/ÄBC") == "10.1234/Äbc"


def test_normalization_is_idempotent():
    once = normalize_doi("https://doi.org/10.1234/AbC")
    assert normalize_doi(once) == once


def test_guard_finds_nested_abstracts():
    payload = {"a": [{"b": {"abstract_inverted_index": {}}}], "Abstract": "x"}
    assert sorted(find_excluded_keys(payload)) == ["$.Abstract", "$.a[0].b.abstract_inverted_index"]


def test_write_jsonl_refuses_abstracts(tmp_path):
    with pytest.raises(ExcludedContentError):
        write_jsonl(tmp_path / "x.jsonl", [{"id": 1}, {"id": 2, "abstract": "text"}])
    assert not (tmp_path / "x.jsonl").exists()


def test_jsonl_roundtrip_and_scan(tmp_path):
    write_jsonl(tmp_path / "ok.jsonl", [{"id": 1}, {"id": 2}])
    write_json(tmp_path / "ok.json", {"k": 1})
    assert [r["id"] for r in read_jsonl(tmp_path / "ok.jsonl")] == [1, 2]
    assert scan_tree_for_excluded_content(tmp_path) == []
    (tmp_path / "bad.jsonl").write_text('{"fulltext": "x"}\n', "utf-8")
    assert scan_tree_for_excluded_content(tmp_path)


def test_read_jsonl_rejects_malformed_line(tmp_path):
    (tmp_path / "bad.jsonl").write_text('{"id": 1}\n{oops\n', "utf-8")
    with pytest.raises(ValueError, match="invalid JSON"):
        list(read_jsonl(tmp_path / "bad.jsonl"))


def test_cache_key_ignores_secrets_and_cache_refuses_abstracts(tmp_path):
    assert cache_key("u", {"a": 1, "api_key": "S1"}) == cache_key("u", {"a": 1, "api_key": "S2"})
    assert cache_key("u", {"a": 1}) != cache_key("u", {"a": 2})
    cache = JsonCache(tmp_path)
    cache.set("k", {"record": {"title": "t"}})
    assert cache.get("k") == {"record": {"title": "t"}}
    assert cache.get("missing") is None
    with pytest.raises(ExcludedContentError):
        cache.set("k2", {"record": {"abstract": "x"}})


def test_checkpoint_roundtrip(tmp_path):
    cp = Checkpoint(tmp_path / "cp.json")
    assert cp.load() is None
    cp.save({"next_page": 3})
    assert cp.load() == {"next_page": 3}
    cp.clear()
    assert cp.load() is None
