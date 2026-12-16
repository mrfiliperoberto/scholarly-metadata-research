"""Shared utilities for the scholarly-metadata-research portfolio.

Modules:
    http        -- HTTP client with timeouts, throttling, retries and exponential backoff.
    cache       -- small on-disk JSON cache for API responses (already sanitised).
    checkpoint  -- atomic JSON checkpoints for resumable collection.
    doi         -- DOI normalisation and validation.
    io          -- JSONL helpers, file hashing, and the excluded-content guard.
    logs        -- structured (JSON-lines) logging setup.
"""

__all__ = ["cache", "checkpoint", "doi", "http", "io", "logs"]
