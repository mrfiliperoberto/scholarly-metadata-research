"""HTTP client: retries, backoff, timeouts, HTTP errors, invalid bodies, secret redaction."""

from __future__ import annotations

import logging

import pytest

from scholarly_common.http import (
    HttpClient,
    HttpError,
    InvalidResponseError,
    NotFoundError,
    RateLimitExhaustedError,
    RetriesExhaustedError,
    RetryPolicy,
)


def make(session, sleeps, **kw):
    return HttpClient(user_agent="test", session=session, sleep=sleeps.append,
                      retry=RetryPolicy(max_retries=3, backoff_base_seconds=1.0,
                                        backoff_max_seconds=5.0, max_wait_seconds=30.0), **kw)


def test_success_returns_json(fake_session, response):
    sleeps: list[float] = []
    client = make(fake_session([response(200, {"ok": 1})]), sleeps)
    assert client.get_json("https://x").data == {"ok": 1}
    assert sleeps == []


def test_retries_5xx_with_exponential_backoff(fake_session, response):
    sleeps: list[float] = []
    session = fake_session([response(503, {}), response(502, {}), response(200, {"ok": 1})])
    client = make(session, sleeps)
    assert client.get_json("https://x").data == {"ok": 1}
    assert sleeps == [1.0, 2.0]
    assert len(session.calls) == 3


def test_backoff_is_capped():
    policy = RetryPolicy(backoff_base_seconds=1.0, backoff_max_seconds=5.0)
    assert [policy.delay(i) for i in range(5)] == [1.0, 2.0, 4.0, 5.0, 5.0]


def test_timeout_is_retried_then_gives_up(fake_session, timeout_error):
    sleeps: list[float] = []
    session = fake_session([timeout_error] * 4)
    with pytest.raises(RetriesExhaustedError):
        make(session, sleeps).get_json("https://x")
    assert len(session.calls) == 4  # 1 attempt + 3 retries, never infinite
    assert session.calls[0]["timeout"] == 30.0


def test_429_honours_retry_after(fake_session, response):
    sleeps: list[float] = []
    session = fake_session([response(429, {}, headers={"Retry-After": "7"}), response(200, {})])
    make(session, sleeps).get_json("https://x")
    assert sleeps == [7.0]


def test_429_with_huge_retry_after_stops(fake_session, response):
    session = fake_session([response(429, {}, headers={"Retry-After": "50000"})])
    with pytest.raises(RateLimitExhaustedError):
        make(session, []).get_json("https://x")


def test_404_raises_not_found_without_retry(fake_session, response):
    session = fake_session([response(404, {})])
    with pytest.raises(NotFoundError):
        make(session, []).get_json("https://x")
    assert len(session.calls) == 1


@pytest.mark.parametrize("status", [400, 401, 403])
def test_client_errors_are_not_retried(fake_session, response, status):
    session = fake_session([response(status, {}, text="bad request")])
    with pytest.raises(HttpError) as exc:
        make(session, []).get_json("https://x")
    assert exc.value.status == status
    assert len(session.calls) == 1


def test_invalid_json_body(fake_session, response):
    session = fake_session([response(200, None, text="<html>not json</html>")])
    with pytest.raises(InvalidResponseError):
        make(session, []).get_json("https://x")


def test_throttle_enforces_min_interval(fake_session, response):
    sleeps: list[float] = []
    now = [100.0]
    client = HttpClient(user_agent="t", session=fake_session([response(200, {})] * 2),
                        sleep=sleeps.append, clock=lambda: now[0], min_interval_seconds=0.5)
    client.get_json("https://x")
    client.get_json("https://x")
    assert sleeps == [0.5]


def test_secrets_are_redacted_in_logs(fake_session, response, caplog):
    caplog.set_level(logging.DEBUG)
    session = fake_session([response(503, {}), response(200, {})])
    make(session, []).get_json("https://x", {"api_key": "SECRET123", "mailto": "me@example.org"})
    text = " ".join(str(getattr(r, "fields", "")) + r.getMessage() for r in caplog.records)
    assert "SECRET123" not in text
    assert "me@example.org" not in text
    assert "***" in text
