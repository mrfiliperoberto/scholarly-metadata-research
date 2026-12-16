"""File helpers and the excluded-content guard.

The guard enforces the project's data-scope rule: abstracts and full text must
never be persisted. Any dict key in :data:`EXCLUDED_KEYS` anywhere in a payload
causes :class:`ExcludedContentError`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

EXCLUDED_KEYS: frozenset[str] = frozenset(
    {
        "abstract",
        "abstract_inverted_index",
        "fulltext",
        "full_text",
        "full-text",
        "body_text",
        "jats_abstract",
    }
)


class ExcludedContentError(ValueError):
    """Raised when a payload about to be persisted contains excluded content."""


def find_excluded_keys(obj: Any, path: str = "$") -> list[str]:
    """Return JSON paths of every excluded key found in ``obj`` (recursively)."""
    found: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            child = f"{path}.{key}"
            if str(key).lower() in EXCLUDED_KEYS:
                found.append(child)
            found.extend(find_excluded_keys(value, child))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            found.extend(find_excluded_keys(value, f"{path}[{i}]"))
    return found


def assert_no_excluded_content(obj: Any) -> None:
    """Raise :class:`ExcludedContentError` if ``obj`` contains excluded keys."""
    hits = find_excluded_keys(obj)
    if hits:
        raise ExcludedContentError(f"Excluded content present at: {', '.join(hits[:5])}")


def write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> int:
    """Write records as JSON lines (guarded). Returns the number written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for rec in records:
            assert_no_excluded_content(rec)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    tmp.replace(path)
    return n


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Yield records from a JSON-lines file; raises on malformed lines."""
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: invalid JSON ({exc})") from exc
            if not isinstance(rec, dict):
                raise ValueError(f"{path}:{lineno}: expected a JSON object")
            yield rec


def write_json(path: Path, payload: Any) -> None:
    """Write pretty JSON (guarded)."""
    assert_no_excluded_content(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), "utf-8")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    """Hex SHA-256 of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            digest.update(block)
    return digest.hexdigest()


def scan_tree_for_excluded_content(root: Path) -> list[str]:
    """Scan every ``*.json``/``*.jsonl`` under ``root``; return offending ``file: path`` items."""
    problems: list[str] = []
    for file in sorted(root.rglob("*")):
        if file.suffix == ".jsonl":
            for i, rec in enumerate(read_jsonl(file)):
                problems.extend(f"{file}#{i}: {p}" for p in find_excluded_keys(rec))
        elif file.suffix == ".json":
            with file.open(encoding="utf-8") as fh:
                payload = json.load(fh)
            problems.extend(f"{file}: {p}" for p in find_excluded_keys(payload))
    return problems
