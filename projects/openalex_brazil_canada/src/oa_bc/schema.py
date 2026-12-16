"""Schema for persisted OpenAlex work records (whitelist + validation).

Only whitelisted fields are kept before anything is written to disk. Author
display names, raw affiliation strings and raw author names are dropped in this
project (data minimisation: author *counts* use OpenAlex author IDs).
"""

from __future__ import annotations

from typing import Any

from scholarly_common.io import assert_no_excluded_content

SCHEMA_VERSION = "oa_bc.work.v1"


class SchemaError(ValueError):
    """A record does not satisfy the minimal schema."""


def _slim_institution(inst: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": inst.get("id"),
        "display_name": inst.get("display_name"),
        "ror": inst.get("ror"),
        "country_code": inst.get("country_code"),
        "type": inst.get("type"),
    }


def _slim_authorship(a: dict[str, Any]) -> dict[str, Any]:
    author = a.get("author") or {}
    return {
        "author_position": a.get("author_position"),
        "author_id": author.get("id"),
        "has_orcid": bool(author.get("orcid")),
        "institutions": [_slim_institution(i) for i in (a.get("institutions") or [])],
        "countries": list(a.get("countries") or []),
        "is_corresponding": a.get("is_corresponding"),
    }


def _slim_source(loc: dict[str, Any] | None) -> dict[str, Any] | None:
    if not loc:
        return None
    src = loc.get("source") or {}
    return {
        "source_id": src.get("id"),
        "source_name": src.get("display_name"),
        "source_type": src.get("type"),
        "issn_l": src.get("issn_l"),
        "host_organization_name": src.get("host_organization_name"),
        "is_oa": loc.get("is_oa"),
        "license": loc.get("license"),
        "version": loc.get("version"),
    }


def validate_work(work: Any) -> list[str]:
    """Return a list of schema problems (empty if valid). Fatal problems raise."""
    if not isinstance(work, dict):
        raise SchemaError("Work is not a JSON object")
    wid = work.get("id")
    if not isinstance(wid, str) or not wid.startswith("https://openalex.org/W"):
        raise SchemaError(f"Missing or malformed work id: {wid!r}")
    problems: list[str] = []
    year = work.get("publication_year")
    if year is not None and not isinstance(year, int):
        problems.append("publication_year_not_int")
    if not isinstance(work.get("authorships", []), list):
        raise SchemaError(f"{wid}: authorships is not a list")
    if work.get("cited_by_count") is not None and not isinstance(work.get("cited_by_count"), int):
        problems.append("cited_by_count_not_int")
    return problems


def slim_work(work: dict[str, Any]) -> dict[str, Any]:
    """Keep whitelisted fields only. Raises :class:`SchemaError` on fatal problems."""
    problems = validate_work(work)
    oa = work.get("open_access") or {}
    slim = {
        "schema": SCHEMA_VERSION,
        "id": work["id"],
        "doi": work.get("doi"),
        "title": work.get("title"),
        "publication_year": work.get("publication_year"),
        "publication_date": work.get("publication_date"),
        "type": work.get("type"),
        "cited_by_count": work.get("cited_by_count"),
        "locations_count": work.get("locations_count"),
        "countries_distinct_count": work.get("countries_distinct_count"),
        "institutions_distinct_count": work.get("institutions_distinct_count"),
        "open_access": {
            "is_oa": oa.get("is_oa"),
            "oa_status": oa.get("oa_status"),
            "any_repository_has_fulltext": oa.get("any_repository_has_fulltext"),
        } if oa else None,
        "primary_location": _slim_source(work.get("primary_location")),
        "authorships": [_slim_authorship(a) for a in work.get("authorships") or []],
        "schema_problems": problems,
    }
    assert_no_excluded_content(slim)
    return slim
