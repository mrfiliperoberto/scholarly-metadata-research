"""Workspace self-audit: excluded content, secrets, hashes, environment.

Writes ``local/environment_report.txt``. Exits non-zero if excluded content is
found in data directories or a likely secret is found in tracked text files.
The synthetic fixture ``openalex_works_page.json`` intentionally contains an
``abstract_inverted_index`` key (used to test that it is dropped), so it is
excluded from the content scan.
"""

from __future__ import annotations

import platform
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from scholarly_common.io import scan_tree_for_excluded_content, sha256_file

ROOT = Path(__file__).resolve().parents[1]
DATA_DIRS = [ROOT / "projects" / p / "data" for p in
             ("openalex_brazil_canada", "crossref_metadata_audit")]
SECRET_PATTERNS = [re.compile(p) for p in (
    r"api_key=[A-Za-z0-9]{12,}", r"(?i)crossref-api-key:\s*Bearer\s+\S{8,}",
    r"[A-Za-z0-9._%+-]+@gmail\.com", r"(?i)password\s*=\s*\S+")]
TEXT_SUFFIXES = {".py", ".md", ".toml", ".txt", ".json", ".ps1", ".ipynb", ".example", ""}
SKIP_DIRS = {".venv", "local", "data", "__pycache__", ".git", ".pytest_cache", ".ruff_cache",
             ".mypy_cache"}


def scan_secrets() -> list[str]:
    hits = []
    for f in ROOT.rglob("*"):
        if not f.is_file() or set(f.relative_to(ROOT).parts) & SKIP_DIRS:
            continue
        if f.suffix not in TEXT_SUFFIXES or f.stat().st_size > 2_000_000:
            continue
        text = f.read_text("utf-8", errors="replace")
        hits.extend(f"{f.relative_to(ROOT)}: {p.pattern}" for p in SECRET_PATTERNS
                    if p.search(text))
    return hits


def main() -> int:
    lines = [f"Workspace audit - {datetime.now(UTC).isoformat(timespec='seconds')}",
             f"Python {sys.version.split()[0]} on {platform.platform()}"]
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze", "--exclude-editable"],
                            capture_output=True, text=True, check=True).stdout
    lines += ["", "## Packages", freeze.strip()]
    problems = []
    for d in DATA_DIRS:
        if d.exists():
            problems += scan_tree_for_excluded_content(d)
    lines += ["", "## Excluded-content scan (data directories)",
              "OK: no abstract/full-text keys found" if not problems else "\n".join(problems)]
    secrets = scan_secrets()
    lines += ["", "## Secret scan (non-data text files)",
              "OK: none found" if not secrets else "\n".join(secrets)]
    lines += ["", "## SHA-256 of processed and raw summary files"]
    for d in DATA_DIRS:
        for f in sorted(list((d / "processed").glob("*.*")) + list((d / "processed_v2").glob("*.*"))
                        + list((d / "raw").glob("*.json*"))
                        + list((d / "raw" / "authorship_recovery").glob("*.json"))):
            lines.append(f"{sha256_file(f)}  {f.relative_to(ROOT)}")
    out = ROOT / "local" / "environment_report.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", "utf-8")
    print(f"wrote {out}; excluded-content problems={len(problems)}; secret hits={len(secrets)}")
    return 1 if problems or secrets else 0


if __name__ == "__main__":
    sys.exit(main())
