"""Shared pytest fixtures. All tests are offline: HTTP is replaced by a fake session."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import requests

FIXTURES = Path(__file__).parent / "shared" / "synthetic_fixtures"


class FakeResponse:
    def __init__(self, status: int = 200, payload: Any = None,
                 headers: dict[str, str] | None = None, text: str | None = None) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}
        self.text = text if text is not None else json.dumps(payload)

    def json(self) -> Any:
        if self._payload is None and self.text:
            return json.loads(self.text)  # raises ValueError for invalid JSON
        return self._payload


class FakeSession:
    """Returns queued responses (or raises queued exceptions) and records calls."""

    def __init__(self, responses: list[FakeResponse | Exception]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        if not self.responses:
            raise AssertionError("FakeSession: no more queued responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake_session() -> Callable[[list[FakeResponse | Exception]], FakeSession]:
    return FakeSession


@pytest.fixture
def response() -> type[FakeResponse]:
    return FakeResponse


@pytest.fixture
def timeout_error() -> Exception:
    return requests.Timeout("simulated timeout")


@pytest.fixture
def load_fixture() -> Callable[[str], Any]:
    def _load(name: str) -> Any:
        return json.loads((FIXTURES / name).read_text("utf-8"))
    return _load


@pytest.fixture(autouse=True)
def _no_real_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure no real key/e-mail from the environment leaks into unit tests."""
    if os.environ.get("RUN_INTEGRATION") != "1":
        monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
        monkeypatch.delenv("CROSSREF_MAILTO", raising=False)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("RUN_INTEGRATION") == "1":
        return
    skip = pytest.mark.skip(reason="integration test: set RUN_INTEGRATION=1 to run")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)
