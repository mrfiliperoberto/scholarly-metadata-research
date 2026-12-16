"""Retrieval of the same DOI from Crossref and OpenAlex, with whitelisting and caching.

Crossref work records can contain publisher abstracts (copyright of the
publisher or author). :func:`slim_crossref` keeps a whitelist of fields only, so
abstracts, reference lists and full-text links are dropped *before* caching.
"""

from __future__ import annotations

import logging
import os
from typing import Any, cast
from urllib.parse import quote

from scholarly_common.cache import JsonCache, cache_key
from scholarly_common.http import HttpClient, NotFoundError
from scholarly_common.io import assert_no_excluded_content
from scholarly_common.logs import log_event

logger = logging.getLogger(__name__)

CROSSREF_MAILTO_ENV = "CROSSREF_MAILTO"
CROSSREF_KEEP = ("DOI", "title", "subtitle", "issued", "published-print", "published-online",
                 "published", "type", "container-title", "ISSN", "issn-type", "publisher",
                 "reference-count", "references-count", "is-referenced-by-count", "member",
                 "prefix", "deposited")


def slim_crossref(message: dict[str, Any]) -> dict[str, Any]:
    """Whitelist Crossref fields; authors reduced to name parts, ORCID and sequence."""
    out: dict[str, Any] = {k: message.get(k) for k in CROSSREF_KEEP if k in message}
    out["author"] = [
        {"given": a.get("given"), "family": a.get("family"), "name": a.get("name"),
         "ORCID": a.get("ORCID"), "sequence": a.get("sequence")}
        for a in message.get("author") or []
    ]
    assert_no_excluded_content(out)
    return out


def slim_openalex(work: dict[str, Any]) -> dict[str, Any]:
    """Whitelist OpenAlex fields needed for the comparison."""
    loc = work.get("primary_location") or {}
    src = loc.get("source") or {}
    out = {
        "id": work.get("id"), "doi": work.get("doi"), "title": work.get("title"),
        "publication_year": work.get("publication_year"),
        "publication_date": work.get("publication_date"), "type": work.get("type"),
        "referenced_works_count": work.get("referenced_works_count"),
        "authorships": [
            {"author_position": a.get("author_position"),
             "display_name": (a.get("author") or {}).get("display_name"),
             "raw_author_name": a.get("raw_author_name"),
             "orcid": (a.get("author") or {}).get("orcid")}
            for a in work.get("authorships") or []
        ],
        "source": {"display_name": src.get("display_name"), "issn": src.get("issn"),
                   "issn_l": src.get("issn_l"), "type": src.get("type"),
                   "host_organization_name": src.get("host_organization_name")} if src else None,
    }
    assert_no_excluded_content(out)
    return out


class CrossrefClient:
    """Single-DOI lookups against the Crossref REST API (public or polite pool)."""

    def __init__(self, http: HttpClient, base_url: str = "https://api.crossref.org",
                 cache: JsonCache | None = None, mailto: str | None = None) -> None:
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.cache = cache
        self.mailto = mailto if mailto is not None else (os.environ.get(CROSSREF_MAILTO_ENV)
                                                         or None)

    def _params(self) -> dict[str, str]:
        return {"mailto": self.mailto} if self.mailto else {}

    def get_work(self, doi: str) -> dict[str, Any] | None:
        """Slim Crossref record for ``doi``; ``None`` if Crossref returns 404."""
        url = f"{self.base_url}/works/{quote(doi, safe='/')}"
        key = cache_key(url)
        if self.cache and (hit := self.cache.get(key)) is not None:
            return cast("dict[str, Any] | None", hit.get("record"))
        try:
            resp = self.http.get_json(url, self._params())
            message = resp.data.get("message") if isinstance(resp.data, dict) else None
            if not isinstance(message, dict):
                raise ValueError(f"Crossref response for {doi} has no 'message' object")
            record: dict[str, Any] | None = slim_crossref(message)
        except NotFoundError:
            record = None
            log_event(logger, "crossref_not_found", doi=doi)
        if self.cache:
            self.cache.set(key, {"record": record})
        return record

    def get_agency(self, doi: str) -> str | None:
        """Registration agency id (e.g. ``crossref``, ``datacite``) or ``None`` if unknown."""
        url = f"{self.base_url}/works/{quote(doi, safe='/')}/agency"
        key = cache_key(url)
        if self.cache and (hit := self.cache.get(key)) is not None:
            return cast("str | None", hit.get("agency"))
        try:
            resp = self.http.get_json(url, self._params())
            agency = cast("str | None",
                          ((resp.data.get("message") or {}).get("agency") or {}).get("id"))
        except NotFoundError:
            agency = None
        if self.cache:
            self.cache.set(key, {"agency": agency})
        return agency


class OpenAlexDoiClient:
    """Single-work lookups by DOI on OpenAlex (free of charge per the pricing docs)."""

    def __init__(self, http: HttpClient, base_url: str, select: list[str],
                 cache: JsonCache | None = None) -> None:
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.select = select
        self.cache = cache
        self.api_key = os.environ.get("OPENALEX_API_KEY") or None

    def get_work(self, doi: str) -> dict[str, Any] | None:
        url = f"{self.base_url}/works/doi:{doi}"
        params: dict[str, str] = {"select": ",".join(self.select)}
        key = cache_key(url, params)
        if self.cache and (hit := self.cache.get(key)) is not None:
            return cast("dict[str, Any] | None", hit.get("record"))
        if self.api_key:
            params["api_key"] = self.api_key
        try:
            resp = self.http.get_json(url, params)
            if not isinstance(resp.data, dict):
                raise ValueError(f"OpenAlex response for {doi} is not an object")
            record: dict[str, Any] | None = slim_openalex(resp.data)
        except NotFoundError:
            record = None
            log_event(logger, "openalex_not_found", doi=doi)
        if self.cache:
            self.cache.set(key, {"record": record})
        return record
