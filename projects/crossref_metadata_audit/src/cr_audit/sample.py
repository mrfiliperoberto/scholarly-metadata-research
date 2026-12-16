"""Reproducible stratified DOI sample drawn from the Project 1 corpus.

Sampling frame: in-scope Project 1 works that have a syntactically valid DOI.
Strata: ``country_group`` (BR only / CA only / BR & CA) x publication period.
Allocation: proportional to stratum size (largest-remainder rounding), with at
least one record for every non-empty stratum. Within strata, records are drawn
by simple random sampling with a fixed seed. Records are **not** selected on
completeness, so incomplete records enter the sample at their natural rate.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from scholarly_common.doi import normalize_doi


@dataclass(frozen=True)
class SampleResult:
    sample: pd.DataFrame
    frame_size: int
    frame_excluded_no_doi: int
    allocation: pd.DataFrame


def period_label(year: int | None, periods: list[tuple[int, int]]) -> str | None:
    """Return ``"YYYY-YYYY"`` for the period containing ``year`` (or ``None``)."""
    if year is None or pd.isna(year):
        return None
    for lo, hi in periods:
        if lo <= int(year) <= hi:
            return f"{lo}-{hi}"
    return None


def allocate(sizes: pd.Series, n: int) -> pd.Series:
    """Proportional allocation with largest remainder; every non-empty stratum gets >= 1."""
    sizes = sizes[sizes > 0]
    if n < len(sizes):
        raise ValueError("Sample size smaller than the number of non-empty strata")
    if n > int(sizes.sum()):
        raise ValueError("Sample size larger than the sampling frame")
    exact = sizes / sizes.sum() * n
    alloc = np.floor(exact).astype(int).clip(lower=1)
    alloc = alloc.clip(upper=sizes)
    while alloc.sum() < n:
        room = (alloc < sizes)
        remainder = (exact - alloc).where(room, -np.inf)
        alloc[remainder.idxmax()] += 1
    while alloc.sum() > n:
        reducible = (alloc > 1)
        excess = (alloc - exact).where(reducible, -np.inf)
        alloc[excess.idxmax()] -= 1
    return pd.Series(alloc.astype(int), index=alloc.index)


def draw_sample(works: pd.DataFrame, n: int, seed: int,
                periods: list[tuple[int, int]]) -> SampleResult:
    """Draw the stratified sample. Deterministic for a given input, ``n`` and ``seed``."""
    w = works[works["country_group"].notna()].copy()
    w["doi_norm"] = w["doi"].map(lambda d: normalize_doi(d) if isinstance(d, str) else None)
    excluded = int(w["doi_norm"].isna().sum())
    frame = w[w["doi_norm"].notna()].drop_duplicates("doi_norm").copy()
    frame["period"] = frame["publication_year"].map(lambda y: period_label(y, periods))
    frame = frame[frame["period"].notna()]
    frame["stratum"] = frame["country_group"] + " | " + frame["period"]
    frame = frame.sort_values("work_id").reset_index(drop=True)  # order-independent input
    sizes = frame.groupby("stratum").size()
    alloc = allocate(sizes, n)
    rng = np.random.default_rng(seed)
    parts = []
    for stratum in sorted(alloc.index):
        members = frame[frame["stratum"] == stratum]
        idx = rng.choice(len(members), size=int(alloc[stratum]), replace=False)
        parts.append(members.iloc[np.sort(idx)])
    sample = pd.concat(parts).reset_index(drop=True)
    allocation = pd.DataFrame({"stratum": sizes.index, "frame_size": sizes.values,
                               "sampled": [int(alloc.get(s, 0)) for s in sizes.index]})
    allocation["sampling_fraction"] = allocation["sampled"] / allocation["frame_size"]
    cols = ["work_id", "doi_original", "doi_norm", "publication_year", "type",
            "country_group", "period", "stratum"]
    return SampleResult(sample[cols], len(frame), excluded, allocation)
