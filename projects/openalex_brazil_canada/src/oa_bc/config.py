"""Load and validate the study configuration (TOML)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VALID_ROLES = frozenset({"core", "sensitivity", "related"})


@dataclass(frozen=True)
class ApiConfig:
    base_url: str
    per_page: int
    timeout_seconds: float
    max_retries: int
    backoff_base_seconds: float
    backoff_max_seconds: float
    max_wait_seconds: float
    min_interval_seconds: float
    max_records: int
    budget_reserve_usd: float
    user_agent: str


@dataclass(frozen=True)
class ScopeConfig:
    from_year: int
    to_year: int
    countries: tuple[str, ...]
    country_filter_field: str
    country_group_by_field: str


@dataclass(frozen=True)
class Strategy:
    name: str
    role: str
    field: str
    terms: tuple[str, ...]
    description: str
    year_breakdown: bool = False
    country_field: str | None = None

    @property
    def expression(self) -> str:
        """Boolean search expression (terms joined with uppercase OR)."""
        return " OR ".join(self.terms)


@dataclass(frozen=True)
class StudyConfig:
    api: ApiConfig
    scope: ScopeConfig
    strategies: tuple[Strategy, ...]
    select: tuple[str, ...]

    def strategy(self, name: str) -> Strategy:
        """Return the strategy called ``name``."""
        for s in self.strategies:
            if s.name == name:
                return s
        raise KeyError(f"Unknown strategy: {name}")

    @property
    def core(self) -> Strategy:
        """The single strategy collected at record level."""
        cores = [s for s in self.strategies if s.role == "core"]
        if len(cores) != 1:
            raise ValueError("Exactly one strategy must have role='core'")
        return cores[0]


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        raise ValueError(f"Missing '{key}' in [{where}]")
    return mapping[key]


def parse_config(raw: dict[str, Any]) -> StudyConfig:
    """Build a :class:`StudyConfig` from a parsed TOML mapping, validating it."""
    api_raw = _require(raw, "api", "root")
    api = ApiConfig(**{k: api_raw[k] for k in ApiConfig.__dataclass_fields__})
    scope_raw = _require(raw, "scope", "root")
    scope = ScopeConfig(
        from_year=int(scope_raw["from_year"]),
        to_year=int(scope_raw["to_year"]),
        countries=tuple(c.upper() for c in scope_raw["countries"]),
        country_filter_field=scope_raw["country_filter_field"],
        country_group_by_field=scope_raw["country_group_by_field"],
    )
    if scope.from_year > scope.to_year:
        raise ValueError("scope.from_year must be <= scope.to_year")
    strategies = []
    for s in _require(raw, "strategies", "root"):
        role = s["role"]
        if role not in VALID_ROLES:
            raise ValueError(f"Invalid role {role!r} in strategy {s.get('name')}")
        if not s["terms"]:
            raise ValueError(f"Strategy {s['name']} has no terms")
        strategies.append(
            Strategy(
                name=s["name"], role=role, field=s["field"], terms=tuple(s["terms"]),
                description=s["description"], year_breakdown=bool(s.get("year_breakdown", False)),
                country_field=s.get("country_field"),
            )
        )
    names = [s.name for s in strategies]
    if len(names) != len(set(names)):
        raise ValueError("Strategy names must be unique")
    select = tuple(_require(raw, "collection", "root")["select"])
    if "abstract_inverted_index" in select:
        raise ValueError("abstract_inverted_index must never be selected")
    cfg = StudyConfig(api=api, scope=scope, strategies=tuple(strategies), select=select)
    _ = cfg.core  # validates exactly one core strategy
    return cfg


def load_config(path: Path) -> StudyConfig:
    """Read and validate the TOML configuration at ``path``."""
    with path.open("rb") as fh:
        return parse_config(tomllib.load(fh))


def build_filter(
    cfg: StudyConfig,
    strategy: Strategy | None,
    countries: tuple[str, ...] | None = None,
    country_field: str | None = None,
) -> str:
    """Compose the OpenAlex ``filter`` parameter.

    ``countries`` are OR-ed (``BR|CA``). Search expressions contain no commas, so
    the comma-separated filter syntax is unambiguous.
    """
    codes = countries if countries is not None else cfg.scope.countries
    field = country_field or (strategy.country_field if strategy else None)
    field = field or cfg.scope.country_filter_field
    parts: list[str] = []
    if strategy is not None:
        if "," in strategy.expression:
            raise ValueError("Search expressions must not contain commas")
        parts.append(f"{strategy.field}:{strategy.expression}")
    parts.append(f"{field}:{'|'.join(codes)}")
    parts.append(f"publication_year:{cfg.scope.from_year}-{cfg.scope.to_year}")
    return ",".join(parts)
