"""Matplotlib conventions shared by both projects.

Every figure gets a title, labelled axes with units, a source line, a
methodological note and the analysed period. Figures built from synthetic data
carry a large visible "SYNTHETIC DATA" watermark and a note.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

PALETTE = {"Brazil": "#1b7837", "Canada": "#b2182b", "Brazil & Canada": "#5e3c99",
           "OpenAlex": "#2166ac", "Crossref": "#e08214"}


def finalize(fig: Figure, *, source: str, note: str, period: str, synthetic: bool) -> None:
    """Add footer text (source, note, period) and, if needed, a synthetic watermark."""
    footer = f"Source: {source}. Period: {period}.\nNote: {note}"
    if synthetic:
        footer = "SYNTHETIC DATA - illustrative only, not research results.\n" + footer
        fig.text(0.5, 0.55, "SYNTHETIC DATA", fontsize=40, color="grey", alpha=0.25,
                 ha="center", va="center", rotation=25, weight="bold")
    fig.text(0.01, 0.01, footer, fontsize=7.5, ha="left", va="bottom", wrap=True)
    fig.subplots_adjust(bottom=0.24)


def save(fig: Figure, path: Path) -> Path:
    """Save as PNG (150 dpi) and close."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
