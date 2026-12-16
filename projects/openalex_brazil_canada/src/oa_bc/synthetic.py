"""Deterministic synthetic OpenAlex-like records for tests and demo figures.

Synthetic records are clearly marked: IDs start with ``https://openalex.org/WSYN``,
``schema`` is ``SYNTHETIC``, institutions are fictitious and DOIs use the
``10.5555`` test prefix. They are NOT research data.
"""

from __future__ import annotations

from typing import Any

import numpy as np

FAKE_INSTITUTIONS = {
    "BR": [("https://openalex.org/ISYNBR1", "Synthetic University of Brazil A"),
           ("https://openalex.org/ISYNBR2", "Synthetic Institute of Brazil B")],
    "CA": [("https://openalex.org/ISYNCA1", "Synthetic University of Canada A"),
           ("https://openalex.org/ISYNCA2", "Synthetic College of Canada B")],
    "US": [("https://openalex.org/ISYNUS1", "Synthetic Partner Institute US")],
}
TYPES = ["article", "article", "article", "review", "preprint", "book-chapter"]
OA = ["gold", "green", "closed", "hybrid", "bronze", "diamond"]


def _authorship(i: int, country: str | None, rng: np.random.Generator) -> dict[str, Any]:
    insts = []
    if country is not None:
        iid, name = FAKE_INSTITUTIONS[country][int(rng.integers(len(FAKE_INSTITUTIONS[country])))]
        insts.append({"id": iid, "display_name": name, "ror": None,
                      "country_code": country, "type": "education"})
    return {"author_position": "first" if i == 0 else "middle",
            "author_id": f"https://openalex.org/ASYN{int(rng.integers(1, 400)):04d}",
            "has_orcid": bool(rng.random() < 0.5), "institutions": insts,
            "countries": [country] if country else [], "is_corresponding": i == 0}


def make_records(n: int = 300, seed: int = 42, from_year: int = 2015,
                 to_year: int = 2025) -> list[dict[str, Any]]:
    """Return ``n`` synthetic slim work records (deterministic for a given seed)."""
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        year = int(rng.integers(from_year, to_year + 1))
        r = rng.random()
        countries = ["BR"] if r < 0.45 else ["CA"] if r < 0.85 else ["BR", "CA"]
        if rng.random() < 0.2:
            countries.append("US")
        auths = [_authorship(i, c, rng) for i, c in enumerate(countries)]
        if rng.random() < 0.05:
            auths.append(_authorship(len(auths), None, rng))  # affiliation without country
        status = OA[int(rng.integers(len(OA)))]
        out.append({
            "schema": "SYNTHETIC", "id": f"https://openalex.org/WSYN{k:06d}",
            "doi": f"https://doi.org/10.5555/synthetic.{k}" if rng.random() < 0.9 else None,
            "title": f"Synthetic work {k}", "publication_year": year,
            "publication_date": f"{year}-{int(rng.integers(1, 13)):02d}-15",
            "type": TYPES[int(rng.integers(len(TYPES)))],
            "cited_by_count": int(rng.poisson(max(1, (to_year - year)) * 2)),
            "locations_count": 1, "countries_distinct_count": len(set(countries)),
            "institutions_distinct_count": len(auths),
            "open_access": {"is_oa": status != "closed", "oa_status": status,
                            "any_repository_has_fulltext": None},
            "primary_location": {"source_id": "https://openalex.org/SSYN1",
                                 "source_name": "Synthetic Journal", "source_type": "journal",
                                 "issn_l": None, "host_organization_name": None,
                                 "is_oa": status != "closed", "license": None, "version": None},
            "authorships": auths, "schema_problems": [],
        })
    return out
