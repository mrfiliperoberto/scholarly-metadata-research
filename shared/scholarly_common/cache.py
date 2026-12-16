"""On-disk JSON cache.

The cache stores *sanitised* payloads only: callers must strip excluded content
(abstracts, full text) before calling :meth:`JsonCache.set`. The guard in
:mod:`scholarly_common.io` is applied here as a second line of defence.
Secret parameters are excluded from cache keys so keys never encode credentials.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from scholarly_common.io import assert_no_excluded_content
from scholarly_common.logs import SECRET_PARAM_NAMES


def cache_key(url: str, params: Mapping[str, Any] | None = None) -> str:
    """Deterministic key from URL and non-secret parameters."""
    clean = {
        k: str(v) for k, v in (params or {}).items() if k.lower() not in SECRET_PARAM_NAMES
    }
    raw = url + "?" + json.dumps(clean, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically (temp file + replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


class JsonCache:
    """Directory of ``<sha256>.json`` files."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def get(self, key: str) -> Any | None:
        """Return the cached payload or ``None`` if absent."""
        path = self._path(key)
        if not path.exists():
            return None
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)

    def set(self, key: str, payload: Any) -> None:
        """Store ``payload`` (must not contain excluded content)."""
        assert_no_excluded_content(payload)
        atomic_write_text(self._path(key), json.dumps(payload, ensure_ascii=False))
