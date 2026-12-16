"""DOI normalisation.

Rules (documented in docs/DECISIONS.md):
1. Strip surrounding and internal whitespace (DOIs cannot contain whitespace).
2. Remove resolver prefixes: ``https://doi.org/``, ``http://doi.org/``,
   ``https://dx.doi.org/``, ``http://dx.doi.org/`` and ``doi:`` (case-insensitive).
3. Lower-case ASCII letters only. The DOI Handbook (2025 PDF, section "Case
   Insensitivity of the DOI Name", p. 38) makes DOI names case-insensitive "only
   with respect to the Basic Latin Unicode block"; non-ASCII characters are left
   untouched so non-equivalent DOIs are never merged.
4. Validate the ``10.<registrant>/<suffix>`` shape; invalid input yields ``None``.
5. Percent-encoding is *not* decoded, because ``%`` is legal in a DOI suffix.

The original string is never overwritten: callers keep it in a separate field.
"""

from __future__ import annotations

import re

DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
_PREFIXES: tuple[str, ...] = (
    "https://doi.org/",
    "http://doi.org/",
    "https://dx.doi.org/",
    "http://dx.doi.org/",
    "doi:",
)
_WHITESPACE = re.compile(r"\s+")
_ASCII_UPPER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def normalize_doi(raw: str | None) -> str | None:
    """Return the normalised DOI, or ``None`` if ``raw`` is empty or not a DOI."""
    if raw is None:
        return None
    value = _WHITESPACE.sub("", raw)
    lowered = value.translate(_ASCII_UPPER)
    for prefix in _PREFIXES:
        if lowered.startswith(prefix):
            lowered = lowered[len(prefix):]
            break
    return lowered if DOI_PATTERN.match(lowered) else None


def is_valid_doi(raw: str | None) -> bool:
    """True if ``raw`` normalises to a syntactically valid DOI."""
    return normalize_doi(raw) is not None
