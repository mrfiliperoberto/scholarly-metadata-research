"""HTTP client with timeouts, client-side throttling, retries and exponential backoff.

Design notes
------------
* Retries only on transient conditions: connection errors, timeouts, HTTP 429 and 5xx.
* ``Retry-After`` is honoured, but if the server asks us to wait longer than
  ``RetryPolicy.max_wait_seconds`` (e.g. a *daily* budget is exhausted) we raise
  :class:`RateLimitExhaustedError` instead of sleeping for hours.
* 404 raises :class:`NotFoundError` so callers can distinguish "record absent"
  from failures.
* Other 4xx are not retried (they will not succeed on retry).
* Bodies that are not valid JSON raise :class:`InvalidResponseError`.
* Secrets (API keys, contact e-mail) are redacted before logging.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol, cast

import requests

from scholarly_common.logs import log_event, redact_params

logger = logging.getLogger(__name__)


class HttpError(Exception):
    """Non-recoverable HTTP failure."""

    def __init__(self, message: str, *, status: int | None = None, url: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.url = url


class NotFoundError(HttpError):
    """The requested resource does not exist (HTTP 404)."""


class InvalidResponseError(HttpError):
    """The server answered 200 but the body is not the expected JSON."""


class RateLimitExhaustedError(HttpError):
    """The server asked us to wait longer than we are willing to (budget exhausted)."""


class RetriesExhaustedError(HttpError):
    """A transient failure persisted after all retries."""


@dataclass(frozen=True)
class RetryPolicy:
    """Retry/backoff parameters. Delay for attempt *n* (0-based) is ``base * 2**n`` capped."""

    max_retries: int = 5
    backoff_base_seconds: float = 1.0
    backoff_max_seconds: float = 60.0
    max_wait_seconds: float = 120.0

    def delay(self, attempt: int) -> float:
        """Exponential backoff delay for a 0-based ``attempt``."""
        return float(min(self.backoff_base_seconds * (2**attempt), self.backoff_max_seconds))


@dataclass(frozen=True)
class JsonResponse:
    """A decoded JSON response plus the headers we care about."""

    status: int
    data: Any
    headers: Mapping[str, str] = field(default_factory=dict)


class SessionLike(Protocol):
    """Subset of ``requests.Session`` used here (lets tests inject fakes)."""

    def get(self, url: str, **kwargs: Any) -> Any: ...


RETRYABLE_STATUS: frozenset[int] = frozenset({429, 500, 502, 503, 504})


class HttpClient:
    """Small JSON-over-HTTP GET client with throttling and retries."""

    def __init__(
        self,
        *,
        user_agent: str,
        timeout_seconds: float = 30.0,
        retry: RetryPolicy | None = None,
        min_interval_seconds: float = 0.0,
        session: SessionLike | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.retry = retry or RetryPolicy()
        self.min_interval_seconds = min_interval_seconds
        self._session: SessionLike = (
            session if session is not None else cast(SessionLike, requests.Session())
        )
        self._sleep = sleep
        self._clock = clock
        self._last_request_at: float | None = None
        self._headers = {"User-Agent": user_agent, "Accept": "application/json"}
        if extra_headers:
            self._headers.update(extra_headers)
        self.request_count = 0

    def _throttle(self) -> None:
        if self._last_request_at is None or self.min_interval_seconds <= 0:
            return
        elapsed = self._clock() - self._last_request_at
        if elapsed < self.min_interval_seconds:
            self._sleep(self.min_interval_seconds - elapsed)

    @staticmethod
    def _retry_after(headers: Mapping[str, str]) -> float | None:
        value = headers.get("Retry-After") or headers.get("retry-after")
        if value is None:
            return None
        try:
            return max(0.0, float(value))
        except ValueError:
            return None  # HTTP-date form: fall back to our own backoff

    def get_json(self, url: str, params: Mapping[str, Any] | None = None) -> JsonResponse:
        """GET ``url`` and return decoded JSON, retrying transient failures."""
        safe_params = redact_params(params)
        last_problem = ""
        for attempt in range(self.retry.max_retries + 1):
            self._throttle()
            self._last_request_at = self._clock()
            self.request_count += 1
            try:
                resp = self._session.get(
                    url, params=params, headers=self._headers, timeout=self.timeout_seconds
                )
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_problem = f"{type(exc).__name__}: {exc}"
                log_event(
                    logger, "http_transient_error", logging.WARNING,
                    url=url, params=safe_params, attempt=attempt, error=last_problem,
                )
                if attempt >= self.retry.max_retries:
                    break
                self._sleep(self.retry.delay(attempt))
                continue

            status = int(resp.status_code)
            headers: Mapping[str, str] = dict(resp.headers or {})
            if status == 200:
                try:
                    data = resp.json()
                except ValueError as exc:
                    raise InvalidResponseError(
                        f"Response body is not valid JSON: {exc}", status=status, url=url
                    ) from exc
                log_event(logger, "http_ok", logging.DEBUG, url=url, params=safe_params)
                return JsonResponse(status=status, data=data, headers=headers)
            if status == 404:
                raise NotFoundError("Resource not found", status=status, url=url)
            if status in RETRYABLE_STATUS:
                wait = self._retry_after(headers)
                if wait is not None and wait > self.retry.max_wait_seconds:
                    raise RateLimitExhaustedError(
                        f"Server requested a {wait:.0f}s wait (> {self.retry.max_wait_seconds}s); "
                        "stopping instead of waiting.",
                        status=status, url=url,
                    )
                last_problem = f"HTTP {status}"
                log_event(
                    logger, "http_retryable_status", logging.WARNING,
                    url=url, params=safe_params, attempt=attempt, status=status,
                )
                if attempt >= self.retry.max_retries:
                    break
                self._sleep(wait if wait is not None else self.retry.delay(attempt))
                continue
            body = (getattr(resp, "text", "") or "")[:300]
            raise HttpError(f"HTTP {status}: {body}", status=status, url=url)

        raise RetriesExhaustedError(
            f"Giving up after {self.retry.max_retries + 1} attempts ({last_problem})", url=url
        )
