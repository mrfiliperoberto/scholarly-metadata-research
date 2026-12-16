"""Structured logging: one JSON object per line.

Secrets must never reach the log. Callers pass already-redacted values; the
``redact_params`` helper is provided for query-string parameters.
"""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SECRET_PARAM_NAMES: frozenset[str] = frozenset({"api_key", "mailto", "crossref-api-key"})


class JsonFormatter(logging.Formatter):
    """Render log records as JSON lines, including any ``extra={"fields": {...}}``."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, Mapping):
            payload.update(fields)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(log_file: Path | None = None, level: int = logging.INFO) -> None:
    """Configure the root logger with JSON output to stderr and optionally a file."""
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        root.removeHandler(handler)
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(JsonFormatter())
    root.addHandler(stream)
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(JsonFormatter())
        root.addHandler(file_handler)


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields: Any) -> None:
    """Log ``event`` with structured ``fields``."""
    logger.log(level, event, extra={"fields": fields})


def redact_params(
    params: Mapping[str, Any] | None, secret_names: Iterable[str] = SECRET_PARAM_NAMES
) -> dict[str, Any]:
    """Return a copy of ``params`` with secret values replaced by ``"***"``."""
    if not params:
        return {}
    secrets = {name.lower() for name in secret_names}
    return {k: ("***" if k.lower() in secrets else v) for k, v in params.items()}
