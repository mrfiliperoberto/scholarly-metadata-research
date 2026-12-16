"""Atomic JSON checkpoints so an interrupted collection can resume."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scholarly_common.cache import atomic_write_text


class Checkpoint:
    """A JSON document persisted atomically after every update."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any] | None:
        """Return the saved state or ``None`` if no checkpoint exists."""
        if not self.path.exists():
            return None
        with self.path.open(encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Corrupt checkpoint (not an object): {self.path}")
        return state

    def save(self, state: dict[str, Any]) -> None:
        """Persist ``state`` atomically."""
        atomic_write_text(self.path, json.dumps(state, indent=2, ensure_ascii=False))

    def clear(self) -> None:
        """Delete the checkpoint file if present."""
        self.path.unlink(missing_ok=True)
