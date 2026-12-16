"""ISS-01 regression tests: authorship lists truncated at 100 in OpenAlex list responses.

All data is synthetic (fake IDs, fake names such as "Synthetic Person 7"); no real
author or institution data is used. HTTP is replaced by the fake session fixture.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import pytest

from oa_bc.client import OpenAlexClient
from oa_bc.process import build_tables
from oa_bc.recovery import (
    FLAGS_FILE,
    LIST_AUTHORSHIP_CAP,
    RECOVERY_FILE,
    STATUS_FAILED,
    STATUS_ID_MISMATCH,
    STATUS_NOT_LONGER,
    STATUS_OK,
    STATUS_STILL_TRUNCATED,
    IncompleteAuthorshipsError,
    apply_recovery,
    fetch_truncation_flags,
    recover_authorships,
)
from scholarly_common.http import HttpClient, RetryPolicy

V1_COLUMNS = ["work_id", "n_authorships", "n_institution_links", "institution_countries",
              "has_br", "has_ca", "country_group", "international_collaboration"]


# -- synthetic builders -------------------------------------------------------------------
def wid(n: int) -> str:
    return f"https://openalex.org/W{n}"


def raw_authorship(k: int, cc: str | None) -> dict[str, Any]:
    """Authorship as the API returns it (includes fake names that must be dropped)."""
    insts = [] if cc is None else [{
        "id": f"https://openalex.org/I{cc}{k % 7}", "display_name": f"Synthetic Institute {k % 7}",
        "ror": None, "country_code": cc, "type": "education"}]
    return {
        "author_position": "first" if k == 1 else "middle",
        "author": {"id": f"https://openalex.org/A{k}", "display_name": f"Synthetic Person {k}",
                   "orcid": None},
        "institutions": insts, "countries": [cc] if cc else [],
        "raw_author_name": f"Synthetic Person {k}",
        "raw_affiliation_strings": [f"Synthetic Department {k}"],
        "is_corresponding": k == 1,
    }


def countries_for(n: int, placed: dict[int, str], default: str = "US") -> list[str]:
    """Country per 1-based position: ``placed`` overrides ``default``."""
    return [placed.get(k, default) for k in range(1, n + 1)]


def make_work(n_id: int, countries: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (slim record as in the list response, single-endpoint payload)."""
    from oa_bc.schema import _slim_authorship
    raw = [raw_authorship(k, cc) for k, cc in enumerate(countries, start=1)]
    full_slim = [_slim_authorship(a) for a in raw]
    record = {
        "id": wid(n_id), "doi": None, "title": "Synthetic work", "publication_year": 2021,
        "publication_date": "2021-06-01", "type": "article", "cited_by_count": 0,
        "open_access": {"is_oa": True, "oa_status": "gold"}, "primary_location": None,
        "authorships": full_slim[:LIST_AUTHORSHIP_CAP],
    }
    # The single-work endpoint omits ``is_authors_truncated`` (documented behaviour).
    single = {"id": wid(n_id), "authorships": raw}
    return record, single


def ok_entry(single: dict[str, Any]) -> dict[str, Any]:
    from oa_bc.schema import _slim_authorship
    return {"status": STATUS_OK, "http_status": 200, "is_authors_truncated_single": None,
            "n_authorships_single": len(single["authorships"]),
            "authorships": [_slim_authorship(a) for a in single["authorships"]]}


def client_for(session: Any) -> OpenAlexClient:
    http = HttpClient(user_agent="t", session=session, sleep=lambda s: None,
                      retry=RetryPolicy(max_retries=1))
    return OpenAlexClient(http, "https://api.test", per_page=100, api_key=None)


def group_of(records: list[dict[str, Any]], n_id: int) -> str | None:
    works = build_tables(records).works.set_index("work_id")
    return works.loc[wid(n_id), "country_group"]


# -- Test A: simple truncation (101 authorships, last one Canadian) ----------------------
def test_a_101_authorships_list_response_is_not_complete():
    rec, single = make_work(1, countries_for(101, {1: "BR", 101: "CA"}))
    assert len(rec["authorships"]) == 100
    assert group_of([rec], 1) == "BR only"  # what v1 did from the list response
    with pytest.raises(IncompleteAuthorshipsError):  # flagged but not recovered
        apply_recovery([rec], {rec["id"]: True}, {})
    fixed, audit = apply_recovery([rec], {rec["id"]: True}, {rec["id"]: ok_entry(single)})
    assert group_of(fixed, 1) == "BR & CA"
    assert audit[0]["n_authorships_recovered"] == 1 and audit[0]["classification_changed"]


# -- Test B: first CA institution at position 193 of 208 ----------------------------------
def test_b_canadian_affiliation_after_position_100():
    rec, single = make_work(2, countries_for(208, {1: "BR", 193: "CA", 203: "CA"}))
    fixed, audit = apply_recovery([rec], {rec["id"]: True}, {rec["id"]: ok_entry(single)})
    assert group_of(fixed, 2) == "BR & CA"
    row = audit[0]
    assert (row["n_authorships_list"], row["n_authorships_single"]) == (100, 208)
    assert row["country_group_list"] == "BR only" and row["country_group_full"] == "BR & CA"
    assert row["list_prefix_matches"] is True


# -- Test C: large consortium, countries after position 100 kept --------------------------
def test_c_consortium_over_1000_authorships_keeps_late_countries():
    placed = {1: "BR", 150: "DE", 640: "JP", 999: "CA", 1200: "NG"}
    rec, single = make_work(3, countries_for(1200, placed))
    fixed, audit = apply_recovery([rec], {rec["id"]: True}, {rec["id"]: ok_entry(single)})
    works = build_tables(fixed).works.iloc[0]
    assert set(works["institution_countries"].split(";")) == {"BR", "DE", "JP", "CA", "NG", "US"}
    assert works["n_authorships"] == 1200 and works["international_collaboration"]
    assert audit[0]["institution_countries_list"] == "BR;US"


# -- Test D: truncated, but no Canadian institution anywhere ------------------------------
def test_d_truncated_without_canada_is_not_co_affiliated():
    rec, single = make_work(4, countries_for(450, {1: "BR", 300: "FR"}))
    fixed, audit = apply_recovery([rec], {rec["id"]: True}, {rec["id"]: ok_entry(single)})
    assert group_of(fixed, 4) == "BR only"
    assert audit[0]["classification_changed"] is False
    assert audit[0]["institution_countries_full"] == "BR;FR;US"


def test_d_institution_without_country_is_counted_not_inferred():
    countries: list[Any] = countries_for(150, {1: "BR"})
    countries[119] = None  # position 120 has no institution country (no inference)
    rec, single = make_work(5, countries)
    single["authorships"][119]["institutions"] = [{
        "id": "https://openalex.org/I999", "display_name": "Synthetic Canadian-sounding Institute",
        "ror": None, "country_code": None, "type": "education"}]
    _, audit = apply_recovery([rec], {rec["id"]: True}, {rec["id"]: ok_entry(single)})
    assert audit[0]["n_institutions_without_country_full"] == 1
    assert audit[0]["country_group_full"] == "BR only"


# -- Test E: incomplete recovery blocks classification ------------------------------------
def test_e_http_failure_is_recorded_and_blocks(fake_session, response, tmp_path):
    rec, _ = make_work(6, countries_for(120, {1: "BR", 110: "CA"}))
    session = fake_session([response(500, text="boom"), response(500, text="boom")])
    state = recover_authorships(client_for(session), [rec["id"]], tmp_path / RECOVERY_FILE)
    entry = state["works"][rec["id"]]
    assert entry["status"] == STATUS_FAILED and "authorships" not in entry
    assert state["n_ok"] == 0
    with pytest.raises(IncompleteAuthorshipsError) as err:
        apply_recovery([rec], {rec["id"]: True}, state["works"])
    assert err.value.audit[0]["recovery_status"] == STATUS_FAILED


def test_e_still_truncated_or_wrong_id_is_not_validated(fake_session, response, tmp_path):
    rec, single = make_work(7, countries_for(120, {1: "BR"}))
    still = {**single, "is_authors_truncated": True}
    wrong = {**single, "id": wid(999)}
    session = fake_session([response(200, still)])
    s1 = recover_authorships(client_for(session), [rec["id"]], tmp_path / "a.json")
    assert s1["works"][rec["id"]]["status"] == STATUS_STILL_TRUNCATED
    s2 = recover_authorships(client_for(fake_session([response(200, wrong)])), [rec["id"]],
                             tmp_path / "b.json")
    assert s2["works"][rec["id"]]["status"] == STATUS_ID_MISMATCH
    for s in (s1, s2):
        with pytest.raises(IncompleteAuthorshipsError):
            apply_recovery([rec], {rec["id"]: True}, s["works"])


def test_e_cap_or_short_single_response_is_not_validated(fake_session, response, tmp_path):
    rec, single = make_work(11, countries_for(120, {1: "BR"}))
    capped = {"id": rec["id"], "authorships": [raw_authorship(k, "BR") for k in range(5000)]}
    short = {"id": rec["id"], "authorships": single["authorships"][:100]}
    explicit_false = {**single, "is_authors_truncated": False}
    session = fake_session([response(200, capped), response(200, short),
                            response(200, explicit_false)])
    statuses = []
    for i in range(3):
        st = recover_authorships(client_for(session), [rec["id"]], tmp_path / f"{i}.json")
        statuses.append(st["works"][rec["id"]]["status"])
    assert statuses == [STATUS_STILL_TRUNCATED, STATUS_NOT_LONGER, STATUS_OK]


def test_e_unknown_flag_blocks():
    rec, _ = make_work(8, countries_for(100, {1: "BR"}))
    with pytest.raises(IncompleteAuthorshipsError, match="truncation status"):
        apply_recovery([rec], {}, {})


def test_e_run_process_writes_audit_and_no_tables(tmp_path):
    from oa_bc import CONFIG_PATH
    from oa_bc.config import load_config
    from oa_bc.pipeline import run_process
    from scholarly_common.io import write_jsonl
    rec, _ = make_work(9, countries_for(130, {1: "BR", 120: "CA"}))
    raw, rdir, out = tmp_path / "raw", tmp_path / "rec", tmp_path / "out"
    write_jsonl(raw / "page_00001.jsonl", [rec])
    rdir.mkdir()
    (rdir / FLAGS_FILE).write_text(json.dumps({"flags": {rec["id"]: True}}), "utf-8")
    (rdir / RECOVERY_FILE).write_text(json.dumps({"works": {rec["id"]: {
        "status": STATUS_FAILED, "http_status": 503, "error": "simulated"}}}), "utf-8")
    with pytest.raises(IncompleteAuthorshipsError):
        run_process(load_config(CONFIG_PATH), raw, out, recovery_dir=rdir)
    assert not (out / "works.csv").exists()
    audit = pd.read_csv(out / "authorship_recovery_audit.csv")
    assert audit.loc[0, "recovery_status"] == STATUS_FAILED


def test_recovery_slims_names_and_resumes(fake_session, response, tmp_path):
    rec, single = make_work(10, countries_for(130, {1: "BR", 120: "CA"}))
    path = tmp_path / RECOVERY_FILE
    state = recover_authorships(client_for(fake_session([response(200, single)])),
                                [rec["id"]], path)
    text = path.read_text("utf-8")
    assert "Synthetic Person" not in text and "Synthetic Department" not in text
    assert state["works"][rec["id"]]["n_authorships_single"] == 130
    session = fake_session([])  # already ok: no new request
    recover_authorships(client_for(session), [rec["id"]], path)
    assert session.calls == []


def test_truncation_flags_unknown_when_not_returned(fake_session, response, tmp_path):
    payload = {"meta": {"count": 1}, "results": [{"id": wid(1), "is_authors_truncated": True}]}
    session = fake_session([response(200, payload)])
    state = fetch_truncation_flags(client_for(session), [wid(1), wid(2)],
                                   tmp_path / FLAGS_FILE)
    assert state["flags"] == {wid(1): True, wid(2): None}
    assert (state["n_truncated"], state["n_unknown"]) == (1, 1)
    params = session.calls[0]["params"]
    assert params["filter"] == "openalex:W1|W2" and params["select"] == "id,is_authors_truncated"


# -- Test F: non-truncated works keep their previous results ------------------------------
def test_f_non_truncated_works_unchanged():
    recs = [make_work(20 + i, countries_for(n, {1: cc}))[0]
            for i, (n, cc) in enumerate([(3, "BR"), (100, "CA"), (40, "BR")])]
    flags = {r["id"]: False for r in recs}
    fixed, audit = apply_recovery(recs, flags, {})
    assert audit == []
    before = build_tables(recs).works[V1_COLUMNS]
    after = build_tables(fixed).works
    pd.testing.assert_frame_equal(before, after[V1_COLUMNS])
    assert after["authorships_complete"].all()
    assert not after["authors_truncated_in_list"].any()


# -- Test G: identity of the corpus -------------------------------------------------------
def test_g_recovery_preserves_work_identity():
    trunc, single = make_work(30, countries_for(150, {1: "BR", 140: "CA"}))
    plain = [make_work(31 + i, countries_for(5, {1: "CA"}))[0] for i in range(3)]
    recs = [plain[0], trunc, plain[1], plain[2]]
    flags = {r["id"]: r is trunc for r in recs}
    extra_rec, extra_single = make_work(99, countries_for(150, {1: "BR"}))
    recovered = {trunc["id"]: ok_entry(single), extra_rec["id"]: ok_entry(extra_single)}
    fixed, _ = apply_recovery(recs, flags, recovered)
    assert [r["id"] for r in fixed] == [r["id"] for r in recs]  # same set, same order
    works = build_tables(fixed).works
    assert len(works) == 4 and works["work_id"].is_unique
    assert wid(99) not in set(works["work_id"])  # recovered-but-not-in-corpus is ignored


# -- pipeline integration (offline) -------------------------------------------------------
def _write_corpus(tmp_path: Any, recs: list[dict[str, Any]], flags: dict[str, bool],
                  recovered: dict[str, Any]) -> tuple[Any, Any]:
    from scholarly_common.io import write_jsonl
    raw, rdir = tmp_path / "raw", tmp_path / "rec"
    write_jsonl(raw / "page_00001.jsonl", recs)
    rdir.mkdir()
    (rdir / FLAGS_FILE).write_text(json.dumps({"flags": flags}), "utf-8")
    (rdir / RECOVERY_FILE).write_text(json.dumps({"works": recovered}), "utf-8")
    return raw, rdir


def test_run_process_with_recovery_and_v1_layout(tmp_path):
    from oa_bc import CONFIG_PATH
    from oa_bc.config import load_config
    from oa_bc.pipeline import run_process
    from oa_bc.process import PROVENANCE_COLUMNS
    trunc, single = make_work(40, countries_for(300, {1: "BR", 250: "CA"}))
    plain = make_work(41, countries_for(4, {1: "CA"}))[0]
    raw, rdir = _write_corpus(tmp_path, [trunc, plain], {trunc["id"]: True, plain["id"]: False},
                              {trunc["id"]: ok_entry(single)})
    cfg = load_config(CONFIG_PATH)
    q = run_process(cfg, raw, tmp_path / "v2", recovery_dir=rdir)
    v2 = pd.read_csv(tmp_path / "v2" / "works.csv").set_index("work_id")
    assert v2.loc[trunc["id"], "country_group"] == "BR & CA"
    assert q["authors_truncated_in_list"] == 1 and q["authorships_complete_unknown"] == 0
    assert (tmp_path / "v2" / "authorship_recovery_audit.csv").exists()
    run_process(cfg, raw, tmp_path / "v1")  # no recovery: first-version layout
    v1 = pd.read_csv(tmp_path / "v1" / "works.csv").set_index("work_id")
    assert v1.loc[trunc["id"], "country_group"] == "BR only"
    assert not set(PROVENANCE_COLUMNS) & set(v1.columns)
