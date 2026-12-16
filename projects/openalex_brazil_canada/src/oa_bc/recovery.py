"""ISS-01: recover complete authorship lists for works truncated in list responses.

Why this exists
---------------
In OpenAlex *list* responses (filter, search and sample results) a work shows only
its **first 100 authorships**; ``is_authors_truncated`` says when it has more. The
single-work endpoint shows all of them (up to 5,000). Filters such as
``authorships.institutions.country_code`` search *every* authorship. The first
version of this project classified countries from the list response, so a work
whose only Canadian institution appears after position 100 was matched by the
``CA`` filter but classified locally as ``BR only``.

Procedure
---------
1. :func:`fetch_truncation_flags` reads the official ``is_authors_truncated`` flag
   for every corpus work (list endpoint, ``openalex:`` ID filter, ``select=id,
   is_authors_truncated``). Unknown flags are kept as ``None``, never assumed.
2. :func:`recover_authorships` fetches each truncated work from the single-work
   endpoint (which, as documented, *omits* ``is_authors_truncated``), slims the
   authorships with the same whitelist as the collection (no author names, no raw
   affiliation strings) and checkpoints after every work.
3. :func:`apply_recovery` replaces the truncated authorship lists with the
   complete ones. If any truncated work has no successful, complete recovery, it
   raises :class:`IncompleteAuthorshipsError`: no classification is produced from
   incomplete data.

The original raw pages are never modified; recovered data lives in its own folder.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from oa_bc.client import MAX_IDS_PER_FILTER, OpenAlexClient
from oa_bc.process import classify_country_group, institution_countries
from oa_bc.schema import _slim_authorship
from scholarly_common.checkpoint import Checkpoint
from scholarly_common.http import HttpError
from scholarly_common.io import assert_no_excluded_content
from scholarly_common.logs import log_event

logger = logging.getLogger(__name__)

LIST_AUTHORSHIP_CAP = 100
# The single-work endpoint shows at most 5,000 authorships; a list of exactly this
# length cannot be shown to be complete.
SINGLE_AUTHORSHIP_CAP = 5_000
FLAGS_FILE = "truncation_flags.json"
RECOVERY_FILE = "recovered_authorships.json"
FLAG_SELECT = ["id", "is_authors_truncated"]
SINGLE_SELECT = ["id", "authorships", "is_authors_truncated"]

STATUS_OK = "ok"
STATUS_FAILED = "failed"
STATUS_STILL_TRUNCATED = "still_truncated"
STATUS_ID_MISMATCH = "id_mismatch"
STATUS_INVALID = "invalid_payload"
STATUS_NOT_LONGER = "not_longer_than_list"


class IncompleteAuthorshipsError(RuntimeError):
    """A work needed a complete authorship list that is not available.

    ``audit`` carries the audit rows built so far (including the failures), so the
    caller can persist them before stopping.
    """

    def __init__(self, message: str, audit: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.audit = audit or []


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# -- step 1: official truncation flags ----------------------------------------------------
def fetch_truncation_flags(client: OpenAlexClient, work_ids: Sequence[str], out_path: Path,
                           batch_size: int = MAX_IDS_PER_FILTER) -> dict[str, Any]:
    """Read ``is_authors_truncated`` for ``work_ids``; resumable, saved after each batch.

    Returns ``{"flags": {work_id: True | False | None}, ...}``; ``None`` = not returned
    by the API or not a boolean (unknown, never assumed False).
    """
    cp = Checkpoint(out_path)
    state = cp.load() or {
        "endpoint": "/works?filter=openalex:<ids>", "select": FLAG_SELECT,
        "batch_size": batch_size, "started_at": _now(), "flags": {}, "done": False,
    }
    flags: dict[str, bool | None] = state["flags"]
    todo = [w for w in work_ids if w not in flags]
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        results = client.works_by_ids(batch, FLAG_SELECT)
        returned = {r.get("id"): r.get("is_authors_truncated") for r in results}
        for wid in batch:
            value = returned.get(wid)
            flags[wid] = value if isinstance(value, bool) else None
        state["spent_usd_last_run"] = round(client.spent_usd, 6)
        state["last_remaining_usd"] = client.last_remaining_usd
        cp.save(state)
    state["done"] = True
    state["finished_at"] = _now()
    state["n_works"] = len(flags)
    state["n_truncated"] = sum(1 for v in flags.values() if v is True)
    state["n_unknown"] = sum(1 for v in flags.values() if v is None)
    cp.save(state)
    log_event(logger, "truncation_flags_done", n=state["n_works"],
              truncated=state["n_truncated"], unknown=state["n_unknown"],
              remaining_usd=client.last_remaining_usd)
    return state


# -- step 2: complete authorship lists ----------------------------------------------------
def recover_authorships(client: OpenAlexClient, work_ids: Iterable[str],
                        out_path: Path) -> dict[str, Any]:
    """Fetch complete authorships for ``work_ids`` from the single-work endpoint.

    One entry per work in ``state["works"]`` with a ``status``; only ``ok`` entries
    carry authorships that downstream code will use (see :func:`_validate_single`).
    Works already ``ok`` are not fetched again.
    """
    cp = Checkpoint(out_path)
    state = cp.load() or {"endpoint": "/works/{id}", "select": SINGLE_SELECT,
                          "started_at": _now(), "works": {}}
    works: dict[str, Any] = state["works"]
    for wid in work_ids:
        if works.get(wid, {}).get("status") == STATUS_OK:
            continue
        entry: dict[str, Any] = {"retrieved_at": _now()}
        try:
            data = client.get_work(wid, SINGLE_SELECT)
        except HttpError as exc:
            entry.update(status=STATUS_FAILED, http_status=exc.status,
                         error=f"{type(exc).__name__}: {exc}")
        else:
            entry.update(_validate_single(wid, data))
        works[wid] = entry
        cp.save(state)
        log_event(logger, "authorship_recovery", work_id=wid, status=entry["status"],
                  n=entry.get("n_authorships_single"))
    state["finished_at"] = _now()
    state["n_ok"] = sum(1 for e in works.values() if e.get("status") == STATUS_OK)
    state["n_not_ok"] = len(works) - state["n_ok"]
    cp.save(state)
    return state


def _validate_single(wid: str, data: Any) -> dict[str, Any]:
    """Completeness rule for a single-work response of a list-truncated work.

    ``ok`` requires: the requested ID; ``is_authors_truncated`` absent (documented for
    this endpoint) or ``False``; more than 100 authorships (the list response was
    flagged truncated); fewer than 5,000 (at the cap completeness is unprovable).
    """
    if not isinstance(data, dict) or not isinstance(data.get("authorships"), list):
        return {"status": STATUS_INVALID, "http_status": 200,
                "error": "payload has no authorships list"}
    if data.get("id") != wid:
        return {"status": STATUS_ID_MISMATCH, "http_status": 200,
                "error": f"requested {wid}, got {data.get('id')!r}"}
    authorships = [_slim_authorship(a) for a in data["authorships"]]
    assert_no_excluded_content(authorships)
    truncated = data.get("is_authors_truncated")
    n = len(authorships)
    if truncated is True or n >= SINGLE_AUTHORSHIP_CAP:
        status = STATUS_STILL_TRUNCATED
    elif n <= LIST_AUTHORSHIP_CAP:
        status = STATUS_NOT_LONGER
    else:
        status = STATUS_OK
    return {"status": status, "http_status": 200, "is_authors_truncated_single": truncated,
            "n_authorships_single": len(authorships), "authorships": authorships}


# -- step 3: apply ------------------------------------------------------------------------
def _author_ids(authorships: list[dict[str, Any]]) -> list[Any]:
    return [a.get("author_id") for a in authorships]


def apply_recovery(records: Sequence[dict[str, Any]], flags: dict[str, bool | None],
                   recovered: dict[str, Any]) -> tuple[list[dict[str, Any]],
                                                       list[dict[str, Any]]]:
    """Return (records with complete authorships, audit rows for truncated works).

    * Works flagged ``False`` are returned unchanged (plus provenance fields).
    * Works flagged ``True`` get the recovered list if its status is ``ok``.
    * Any work with an unknown flag, or flagged ``True`` without an ``ok`` recovery,
      raises :class:`IncompleteAuthorshipsError` (listing every such work).
    The set and order of work IDs is preserved exactly.
    """
    unknown = [r["id"] for r in records if flags.get(r["id"]) is None]
    if unknown:
        raise IncompleteAuthorshipsError(
            f"{len(unknown)} work(s) have no known truncation status, e.g. {unknown[:3]}")
    out: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    failed: list[str] = []
    for rec in records:
        wid = rec["id"]
        if flags[wid] is False:
            out.append({**rec, "authors_truncated_in_list": False,
                        "authorships_complete": True})
            continue
        entry = recovered.get(wid) or {}
        listed = rec.get("authorships") or []
        row: dict[str, Any] = {
            "work_id": wid, "publication_year": rec.get("publication_year"),
            "n_authorships_list": len(listed), "is_authors_truncated_list": True,
            "recovery_status": entry.get("status", "not_attempted"),
            "http_status": entry.get("http_status"),
            "is_authors_truncated_single": entry.get("is_authors_truncated_single"),
            "n_authorships_single": entry.get("n_authorships_single"),
            "retrieved_at": entry.get("retrieved_at"),
            "error": entry.get("error"),
        }
        if entry.get("status") != STATUS_OK:
            failed.append(wid)
            audit.append(row)
            continue
        full = entry["authorships"]
        list_codes, _, _ = institution_countries(rec)
        full_rec = {**rec, "authorships": full, "authors_truncated_in_list": True,
                    "authorships_complete": True}
        full_codes, n_inst, n_missing = institution_countries(full_rec)
        row.update(
            list_prefix_matches=_author_ids(listed) == _author_ids(full[:len(listed)]),
            n_authorships_recovered=len(full) - len(listed),
            n_institution_links_full=n_inst,
            n_institutions_without_country_full=n_missing,
            institution_countries_list=";".join(sorted(list_codes)),
            institution_countries_full=";".join(sorted(full_codes)),
            country_group_list=classify_country_group(list_codes),
            country_group_full=classify_country_group(full_codes),
        )
        row["classification_changed"] = row["country_group_list"] != row["country_group_full"]
        audit.append(row)
        out.append(full_rec)
    if failed:
        raise IncompleteAuthorshipsError(
            f"{len(failed)} truncated work(s) lack a complete authorship list: {failed}",
            audit)
    if [r["id"] for r in out] != [r["id"] for r in records]:
        raise AssertionError("Work identity changed during recovery")  # defensive
    return out, audit
