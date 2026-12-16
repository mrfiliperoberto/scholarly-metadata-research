"""Integration tests: real API calls, bounded and opt-in (RUN_INTEGRATION=1).

Each test makes at most two requests, using endpoints that are free of charge
(OpenAlex single-work lookup) or lightweight (one Crossref DOI lookup).
"""

from __future__ import annotations

import pytest

from cr_audit.sources import CrossrefClient, OpenAlexDoiClient
from scholarly_common.http import HttpClient

UA = "scholarly-metadata-research/0.1 (integration test)"
DOI = "10.7717/peerj.4375"  # a widely cited open-access article about open access


@pytest.mark.integration
def test_openalex_single_doi_lookup():
    c = OpenAlexDoiClient(HttpClient(user_agent=UA, min_interval_seconds=1.0),
                          "https://api.openalex.org", ["id", "doi", "title", "authorships"])
    rec = c.get_work(DOI)
    assert rec is not None and rec["doi"].lower().endswith(DOI)
    assert "abstract_inverted_index" not in rec


@pytest.mark.integration
def test_crossref_single_doi_lookup():
    c = CrossrefClient(HttpClient(user_agent=UA, min_interval_seconds=1.0))
    rec = c.get_work(DOI)
    assert rec is not None and rec["DOI"].lower() == DOI
    assert "abstract" not in rec
