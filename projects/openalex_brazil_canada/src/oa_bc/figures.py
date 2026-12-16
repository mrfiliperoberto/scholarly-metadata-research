"""Figures for Project 1. Each function returns the saved PNG path."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from scholarly_common.plotting import PALETTE, finalize, save

SOURCE = "OpenAlex API (openalex.org), CC0; analysis by the author"
OA_ORDER = ["diamond", "gold", "hybrid", "bronze", "green", "closed", "(missing)"]


def plot_counts_by_year(by_year: pd.DataFrame, path: Path, period: str, query_date: str,
                        synthetic: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5))
    for col in ["Brazil", "Canada", "Brazil & Canada"]:
        ax.plot(by_year.index, by_year[col], marker="o", label=col, color=PALETTE[col])
    ax.set_title("Works matching the core open-science search, by institution country and year")
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Number of works (full counting)")
    ax.set_ylim(bottom=0)
    ax.set_xticks(list(by_year.index))
    ax.legend(title="Institution country")
    ax.grid(alpha=0.3)
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=("A work counts for each country with >=1 linked institution; "
                   "'Brazil & Canada' = co-affiliated works. Recent years may be incomplete "
                   f"(indexing lag). Query date {query_date}."))
    return save(fig, path)


def plot_per_10k(share: pd.DataFrame, path: Path, period: str, synthetic: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, g in share.groupby("country"):
        ax.plot(g["publication_year"], g["per_10k"], marker="o", label=label,
                color=PALETTE[str(label)])
    ax.set_title("Core-search works per 10,000 works with an institution in the same country")
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Works per 10,000 national works")
    ax.set_ylim(bottom=0)
    ax.legend(title="Institution country")
    ax.grid(alpha=0.3)
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=("Denominator: all OpenAlex works with >=1 institution in that country and "
                   "year (same definition as numerator). Normalises for growth in indexed output."))
    return save(fig, path)


def plot_share_bars(dist: pd.DataFrame, column: str, path: Path, title: str, xlabel: str,
                    period: str, note: str, order: list[str] | None = None,
                    synthetic: bool = False) -> Path:
    pivot = dist.pivot_table(index=column, columns="country", values="share", fill_value=0.0)
    if order:
        pivot = pivot.reindex([c for c in order if c in pivot.index]
                              + [c for c in pivot.index if c not in order])
    else:
        pivot = pivot.sort_values(by=list(pivot.columns), ascending=True)
    fig, ax = plt.subplots(figsize=(8, max(4.5, 0.4 * len(pivot) + 2)))
    (pivot * 100).plot.barh(ax=ax, color=[PALETTE[c] for c in pivot.columns])
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("")
    ax.set_xlim(left=0)
    ax.legend(title="Institution country")
    ax.grid(axis="x", alpha=0.3)
    finalize(fig, source=SOURCE, period=period, note=note, synthetic=synthetic)
    fig.subplots_adjust(left=0.24)
    return save(fig, path)


def plot_oa_share_by_year(oa: pd.DataFrame, path: Path, period: str,
                          synthetic: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, g in oa.groupby("country"):
        ax.plot(g["publication_year"], g["oa_share"] * 100, marker="o", label=label,
                color=PALETTE[str(label)])
    ax.set_title("Share of core-search works with an open-access copy (OpenAlex is_oa)")
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Works with is_oa = true (%)")
    ax.set_ylim(0, 100)
    ax.legend(title="Institution country")
    ax.grid(alpha=0.3)
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=("Denominator: works with known is_oa. Open-access status is a property of "
                   "the publication, not a measure of open-science practice."))
    return save(fig, path)


def plot_citations_by_year(cit: pd.DataFrame, path: Path, period: str, query_date: str,
                           synthetic: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, g in cit.groupby("country"):
        g = g.sort_values("period")
        ax.plot(g["period"], g["median"], marker="o", label=f"{label} (median)",
                color=PALETTE[str(label)])
        ax.fill_between(g["period"].astype(int), g["q1"], g["q3"], alpha=0.15,
                        color=PALETTE[str(label)])
    ax.set_title("Citation counts of core-search works by publication year (median, IQR)")
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Citations received (count, OpenAlex cited_by_count)")
    ax.set_ylim(bottom=0)
    ax.legend()
    ax.grid(alpha=0.3)
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=(f"Counts as of {query_date}; older works have longer citation windows. "
                   "Citations are not a measure of quality. Shaded band = interquartile range."))
    return save(fig, path)


def plot_top_institutions(top: pd.DataFrame, path: Path, period: str,
                          synthetic: bool = False) -> Path:
    countries = list(dict.fromkeys(top["country"]))
    fig, axes = plt.subplots(1, len(countries), figsize=(12, 6.5), squeeze=False)
    for ax, label in zip(axes[0], countries, strict=True):
        g = top[top["country"] == label].sort_values("works")
        names = [str(n)[:45] for n in g["institution_name"].fillna("(unnamed)")]
        ax.barh(names, g["works"], color=PALETTE[label])
        ax.set_title(f"{label}: institutions with most works")
        ax.set_xlabel("Number of works (full counting)")
        ax.tick_params(axis="y", labelsize=7)
        ax.set_xlim(left=0)
    fig.suptitle("Institutions linked to core-search works (top 15 per country)")
    fig.tight_layout(rect=(0, 0.12, 1, 0.96))
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=("A work counts once per institution regardless of how many authors share it. "
                   "Institution matching by OpenAlex; unmatched affiliations are not shown."))
    return save(fig, path)


def plot_sensitivity(sens: pd.DataFrame, path: Path, period: str, query_date: str,
                     synthetic: bool = False) -> Path:
    d = sens.set_index("strategy")[["Brazil", "Canada"]]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    d.plot.barh(ax=ax, color=[PALETTE["Brazil"], PALETTE["Canada"]], logx=False)
    ax.set_title("Search-strategy sensitivity: works per country under alternative definitions")
    ax.set_xlabel("Number of works (full counting, API counts)")
    ax.set_ylabel("Strategy")
    ax.set_xlim(left=0)
    ax.grid(axis="x", alpha=0.3)
    ax.legend(title="Institution country")
    finalize(fig, source=SOURCE, period=period, synthetic=synthetic,
             note=("'related_*' strategies are adjacent dimensions, not open science itself. "
                   f"Counts from OpenAlex group_by on {query_date}; linear scale."))
    fig.subplots_adjust(left=0.27)
    return save(fig, path)
