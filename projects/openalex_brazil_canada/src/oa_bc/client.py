"""OpenAlex API client: counts, group-by, resumable paging, DOI lookup.

Paging modes
------------
* With an API key (env ``OPENALEX_API_KEY``): cursor paging (``cursor=*``,
  then ``meta.next_cursor``), the documented method for large result sets.
* Without a key: OpenAlex documents that following ``next_cursor`` returns 401,
  so we fall back to basic page paging, which is limited to the first 10,000
  results (``page * per_page <= 10000``). The cap is enforced here.

Each page is written to its own file (``page_00001.jsonl``) and the checkpoint is
updated afterwards, so re-running after an interruption rewrites at most one page
and never duplicates records (deduplication by work ID happens again downstream).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from oa_bc.config import ApiConfig
from oa_bc.schema import slim_work
from scholarly_common.checkpoint import Checkpoint
from scholarly_common.http import HttpClient, JsonResponse, NotFoundError, RetryPolicy
from scholarly_common.io import write_json, write_jsonl
from scholarly_common.logs import log_event

logger = logging.getLogger(__name__)

BASIC_PAGING_LIMIT = 10_000
API_KEY_ENV = "OPENALEX_API_KEY"
# Maximum number of OpenAlex IDs OR-ed in one ``openalex:`` filter by this project.
MAX_IDS_PER_FILTER = 50


def short_work_id(work_id: str) -> str:
    """``https://openalex.org/W123`` -> ``W123`` (also accepts bare IDs)."""
    short = work_id.rstrip("/").rsplit("/", 1)[-1].upper()
    if not short.startswith("W") or not short[1:].isdigit():
        raise ValueError(f"Not an OpenAlex work ID: {work_id!r}")
    return short


class BudgetReserveReachedError(RuntimeError):
    """Remaining daily budget fell below the configured reserve."""


@dataclass(frozen=True)
class PageResult:
    page_number: int
    records: list[dict[str, Any]]
    total_count: int | None


def make_http_client(api: ApiConfig) -> HttpClient:
    """HTTP client configured from :class:`ApiConfig`."""
    return HttpClient(
        user_agent=api.user_agent,
        timeout_seconds=api.timeout_seconds,
        retry=RetryPolicy(
            max_retries=api.max_retries,
            backoff_base_seconds=api.backoff_base_seconds,
            backoff_max_seconds=api.backoff_max_seconds,
            max_wait_seconds=api.max_wait_seconds,
        ),
        min_interval_seconds=api.min_interval_seconds,
    )


def country_code_from_key(key: str) -> str:
    """``https://openalex.org/countries/BR`` -> ``BR`` (also accepts bare codes)."""
    return key.rstrip("/").rsplit("/", 1)[-1].upper()


class OpenAlexClient:
    """Thin domain client over :class:`HttpClient`."""

    def __init__(
        self,
        http: HttpClient,
        base_url: str = "https://api.openalex.org",
        per_page: int = 100,
        api_key: str | None = None,
        budget_reserve_usd: float = 0.0,
    ) -> None:
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.per_page = per_page
        self.api_key = api_key if api_key is not None else (os.environ.get(API_KEY_ENV) or None)
        self.budget_reserve_usd = budget_reserve_usd
        self.last_remaining_usd: float | None = None
        self.spent_usd = 0.0

    # -- low level -----------------------------------------------------------------
    def _params(self, **params: Any) -> dict[str, Any]:
        out = {k: v for k, v in params.items() if v is not None}
        if self.api_key:
            out["api_key"] = self.api_key
        return out

    def _track_budget(self, resp: JsonResponse) -> None:
        cost = resp.headers.get("X-RateLimit-Cost-USD")
        remaining = resp.headers.get("X-RateLimit-Remaining-USD")
        if cost is not None:
            try:
                self.spent_usd += float(cost)
            except ValueError:
                log_event(logger, "unparseable_cost_header", logging.WARNING, value=cost)
        if remaining is not None:
            try:
                self.last_remaining_usd = float(remaining)
            except ValueError:
                log_event(logger, "unparseable_budget_header", logging.WARNING, value=remaining)

    def _check_budget(self) -> None:
        if (
            self.last_remaining_usd is not None
            and self.last_remaining_usd < self.budget_reserve_usd
        ):
            raise BudgetReserveReachedError(
                f"Remaining budget ${self.last_remaining_usd:.4f} is below the reserve "
                f"${self.budget_reserve_usd:.4f}; stopping (resume later from checkpoint)."
            )

    def _get(self, path: str, **params: Any) -> dict[str, Any]:
        self._check_budget()
        resp = self.http.get_json(f"{self.base_url}{path}", self._params(**params))
        self._track_budget(resp)
        if not isinstance(resp.data, dict):
            raise ValueError(f"Unexpected payload type from {path}: {type(resp.data).__name__}")
        return resp.data

    # -- queries -------------------------------------------------------------------
    def count(self, filter_: str) -> int:
        """Number of works matching ``filter_``."""
        data = self._get("/works", filter=filter_, per_page=1, select="id")
        return int(data["meta"]["count"])

    def group_by(self, filter_: str, key: str) -> tuple[int, list[dict[str, Any]]]:
        """Return (total matching works, groups) for ``group_by=key``."""
        data = self._get("/works", filter=filter_, group_by=key)
        groups = data.get("group_by")
        if not isinstance(groups, list):
            raise ValueError("group_by response has no 'group_by' list")
        return int(data["meta"]["count"]), groups

    def get_work_by_doi(self, doi: str, select: list[str] | None = None) -> dict[str, Any] | None:
        """Single work by normalised DOI, or ``None`` if OpenAlex has no such DOI."""
        try:
            return self._get(f"/works/doi:{doi}", select=",".join(select) if select else None)
        except NotFoundError:
            return None

    def works_by_ids(self, work_ids: Sequence[str], select: list[str]) -> list[dict[str, Any]]:
        """List-endpoint lookup of up to ``MAX_IDS_PER_FILTER`` works by OpenAlex ID.

        Note: list responses show at most the first 100 authorships of a work.
        """
        if not work_ids or len(work_ids) > MAX_IDS_PER_FILTER:
            raise ValueError(f"Need 1..{MAX_IDS_PER_FILTER} work IDs, got {len(work_ids)}")
        short = [short_work_id(w) for w in work_ids]
        data = self._get("/works", filter="openalex:" + "|".join(short),
                         select=",".join(select), per_page=len(short))
        results = data.get("results")
        if not isinstance(results, list):
            raise ValueError("Response has no 'results' list")
        return results

    def get_work(self, work_id: str, select: list[str]) -> dict[str, Any]:
        """Single-work endpoint (shows the complete authorship list, up to 5,000)."""
        return self._get(f"/works/{short_work_id(work_id)}", select=",".join(select))

    def iter_pages(
        self, filter_: str, select: list[str], max_records: int, start_page: int = 1,
        cursor: str | None = None,
    ) -> Iterator[tuple[PageResult, str | None]]:
        """Yield (page, next_cursor). Uses cursor paging when a key is set, else page paging."""
        use_cursor = bool(self.api_key)
        page = start_page
        collected = (start_page - 1) * self.per_page
        next_cursor = cursor if cursor is not None else ("*" if use_cursor else None)
        while collected < max_records:
            if not use_cursor and page * self.per_page > BASIC_PAGING_LIMIT:
                log_event(logger, "basic_paging_limit_reached", logging.WARNING, page=page)
                return
            params: dict[str, Any] = {
                "filter": filter_, "select": ",".join(select), "per_page": self.per_page,
            }
            if use_cursor:
                params["cursor"] = next_cursor
            else:
                params["page"] = page
            data = self._get("/works", **params)
            results = data.get("results")
            if not isinstance(results, list):
                raise ValueError("Response has no 'results' list")
            meta = data.get("meta") or {}
            next_cursor = meta.get("next_cursor") if use_cursor else None
            remaining = max_records - collected
            records = results[:remaining]
            yield PageResult(page, records, meta.get("count")), next_cursor
            collected += len(records)
            if not results or (use_cursor and not next_cursor):
                return
            if len(results) < self.per_page:
                return
            page += 1


def collect_strategy(
    client: OpenAlexClient,
    filter_: str,
    select: list[str],
    out_dir: Path,
    max_records: int,
) -> dict[str, Any]:
    """Collect (resumably) all pages for ``filter_`` into ``out_dir``. Returns the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = Checkpoint(out_dir / "checkpoint.json")
    state = checkpoint.load()
    if state and state.get("filter") != filter_:
        raise ValueError(
            "Existing checkpoint was created for a different filter; move it away to restart."
        )
    if state and state.get("done"):
        log_event(logger, "collection_already_complete", pages=state.get("pages_written"))
        return state
    state = state or {
        "filter": filter_, "select": select, "max_records": max_records,
        "paging_mode": "cursor" if client.api_key else "page",
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "next_page": 1, "next_cursor": None, "pages_written": 0, "records_written": 0,
        "total_count_reported": None, "done": False,
    }
    for page, next_cursor in client.iter_pages(
        filter_, select, max_records,
        start_page=int(state["next_page"]), cursor=state.get("next_cursor"),
    ):
        slim = [slim_work(w) for w in page.records]
        write_jsonl(out_dir / f"page_{page.page_number:05d}.jsonl", slim)
        state.update(
            next_page=page.page_number + 1, next_cursor=next_cursor,
            pages_written=page.page_number,
            records_written=int(state["records_written"]) + len(slim),
            total_count_reported=page.total_count,
            last_remaining_usd=client.last_remaining_usd,
        )
        checkpoint.save(state)
        log_event(
            logger, "page_written", page=page.page_number, records=len(slim),
            total=page.total_count, remaining_usd=client.last_remaining_usd,
        )
    state["done"] = True
    state["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    state["truncated_by_cap"] = (
        state["total_count_reported"] is not None
        and int(state["records_written"]) < int(state["total_count_reported"])
    )
    checkpoint.save(state)
    write_json(out_dir / "manifest.json", state)
    return state
