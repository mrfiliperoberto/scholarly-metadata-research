"""Field-level comparison of OpenAlex and Crossref records for the same DOI.

Status vocabulary per field (exactly one per record and field):
    agree            both present and equivalent under the field's rule
    near             both present, not identical after normalisation but similar
                     (titles / journal names only; SequenceMatcher >= threshold)
    disagree         both present and not equivalent
    only_openalex    present in OpenAlex only
    only_crossref    present in Crossref only
    both_missing     absent in both
    not_comparable   both present but the values cannot be mapped to a common
                     vocabulary (document type) or the field is not equivalent
    record_missing   the record itself is absent from at least one source

A divergence is a *difference*, not an error: sources differ in update cycles,
normalisation and definitions (see docs/DECISIONS.md).
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from typing import Any

TAG_RE = re.compile(r"<[^>]+>")
NON_WORD_RE = re.compile(r"[^\w\s]", re.UNICODE)
WS_RE = re.compile(r"\s+")
LEADING_ARTICLE_RE = re.compile(r"^the ")

# Comparable document-type categories. Unmapped values -> not_comparable.
OPENALEX_TYPE_MAP = {
    "article": "article", "review": "article", "editorial": "article", "letter": "article",
    "erratum": "article", "retraction": "article",
    "conference-paper": "proceedings", "conference-abstract": "proceedings",
    "preprint": "preprint", "book-chapter": "chapter", "book": "book", "dataset": "dataset",
    "dissertation": "dissertation", "report": "report", "standard": "standard",
    "peer-review": "peer-review",
}
CROSSREF_TYPE_MAP = {
    "journal-article": "article", "proceedings-article": "proceedings",
    "posted-content": "preprint",
    "book-chapter": "chapter", "book-part": "chapter", "book-section": "chapter",
    "reference-entry": "chapter",
    "book": "book", "monograph": "book", "edited-book": "book", "reference-book": "book",
    "dataset": "dataset", "dissertation": "dissertation", "report": "report",
    "standard": "standard", "peer-review": "peer-review",
}

FIELDS = ["title", "publication_year", "publication_date", "type", "authors_count",
          "authors_names", "orcids", "journal", "issn", "publisher", "references"]


def normalize_text(value: str | None) -> str | None:
    """Casefolded, accent-stripped, tag/punctuation-free text; ``None`` if empty."""
    if value is None:
        return None
    # Unescape before and after tag removal: some records carry double-escaped markup
    # such as "&lt;b&gt;Title&lt;/b&gt;".
    text = html.unescape(TAG_RE.sub(" ", html.unescape(str(value))))
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = NON_WORD_RE.sub(" ", text.casefold())
    text = WS_RE.sub(" ", text).strip()
    text = LEADING_ARTICLE_RE.sub("", text)
    return text or None


def similarity(a: str, b: str) -> float:
    """SequenceMatcher ratio on normalised strings (deterministic)."""
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _presence(oa: Any, cr: Any) -> str | None:
    def present(v: Any) -> bool:
        return v not in (None, "", [], set())
    if present(oa) and present(cr):
        return None
    if present(oa):
        return "only_openalex"
    if present(cr):
        return "only_crossref"
    return "both_missing"


def compare_text(oa: str | None, cr: str | None, threshold: float) -> tuple[str, float | None]:
    a, b = normalize_text(oa), normalize_text(cr)
    status = _presence(a, b)
    if status:
        return status, None
    assert a is not None and b is not None
    if a == b:
        return "agree", 1.0
    ratio = similarity(a, b)
    return ("near" if ratio >= threshold else "disagree"), ratio


@dataclass(frozen=True)
class CrossrefDate:
    year: int | None
    month: int | None
    day: int | None

    @property
    def precision(self) -> str:
        return "day" if self.day else "month" if self.month else "year" if self.year else "none"


def parse_date_parts(obj: dict[str, Any] | None) -> CrossrefDate:
    """Parse Crossref ``{"date-parts": [[Y, M, D]]}`` (partial dates allowed)."""
    try:
        parts = (obj or {}).get("date-parts", [[None]])[0] or [None]
    except (IndexError, TypeError, AttributeError):
        return CrossrefDate(None, None, None)
    vals = [int(p) if isinstance(p, int) else None for p in list(parts) + [None, None]][:3]
    return CrossrefDate(vals[0], vals[1], vals[2])


def compare_date(oa_date: str | None, cr: CrossrefDate) -> tuple[str, int | None]:
    """Compare at Crossref's precision; return (status, |days| difference if both full)."""
    try:
        d = date.fromisoformat(oa_date) if oa_date else None
    except ValueError:
        d = None
    status = _presence(d, cr.year)
    if status:
        return status, None
    assert d is not None
    if cr.precision == "day":
        try:
            crd = date(cr.year or 0, cr.month or 1, cr.day or 1)
        except ValueError:
            return "not_comparable", None
        delta = abs((d - crd).days)
        return ("agree" if delta == 0 else "disagree"), delta
    same = d.year == cr.year and (cr.precision == "year" or d.month == cr.month)
    return ("agree" if same else "disagree"), None


def _orcid(v: str | None) -> str | None:
    if not v:
        return None
    m = re.search(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", v.upper())
    return m.group(1) if m else None


def _issns(values: list[str] | None) -> set[str]:
    return {v.replace("-", "").upper() for v in values or [] if v}


def crossref_author_label(a: dict[str, Any]) -> str | None:
    """Family name for persons, organisation ``name`` otherwise."""
    return a.get("family") or a.get("name")


def author_name_matches(oa_name: str | None, cr_label: str | None) -> bool:
    """True if the Crossref family name is found in the OpenAlex display name.

    Rule: every token of the normalised family name is a token of the OpenAlex
    name, OR (to absorb hyphen/apostrophe/space variants such as "Q'fictivo" vs
    "Qfictivo" or "Fictiva-Exemplar" vs "Fictiva Exemplar") the family name with spaces
    removed (>= 4 characters) is a substring of the OpenAlex name with spaces removed.
    """
    a, b = normalize_text(oa_name), normalize_text(cr_label)
    if not a or not b:
        return False
    tokens = set(a.split())
    if all(t in tokens for t in b.split()):
        return True
    compact_b = b.replace(" ", "")
    return len(compact_b) >= 4 and compact_b in a.replace(" ", "")


def compare_records(oa: dict[str, Any] | None, cr: dict[str, Any] | None,
                    threshold: float = 0.9) -> dict[str, Any]:
    """Compare one DOI. Returns a flat dict of statuses and supporting values."""
    row: dict[str, Any] = {
        "found_openalex": oa is not None, "found_crossref": cr is not None,
    }
    if oa is None or cr is None:
        row.update({f"{f}_status": "record_missing" for f in FIELDS})
        return row
    src = oa.get("source") or {}
    # title
    cr_title = (cr.get("title") or [None])[0]
    row["title_status"], row["title_similarity"] = compare_text(oa.get("title"), cr_title,
                                                                threshold)
    # Crossref stores subtitles separately; OpenAlex titles often include them.
    cr_sub = (cr.get("subtitle") or [None])[0]
    row["title_agrees_with_subtitle"] = False
    if row["title_status"] in {"near", "disagree"} and cr_title and cr_sub:
        status, ratio = compare_text(oa.get("title"), f"{cr_title}: {cr_sub}", threshold)
        if status == "agree":
            row["title_status"], row["title_similarity"] = "agree", ratio
            row["title_agrees_with_subtitle"] = True
    # year and date
    issued = parse_date_parts(cr.get("issued"))
    oa_year = oa.get("publication_year")
    row["year_diff"] = (oa_year - issued.year) if (oa_year and issued.year) else None
    p = _presence(oa_year, issued.year)
    row["publication_year_status"] = p or ("agree" if oa_year == issued.year else "disagree")
    row["crossref_date_precision"] = issued.precision
    row["publication_date_status"], row["date_diff_days"] = compare_date(
        oa.get("publication_date"), issued)
    other_dates = [parse_date_parts(cr.get(k)) for k in ("published-online", "published-print")]
    row["oa_date_matches_other_crossref_date"] = any(
        compare_date(oa.get("publication_date"), d)[0] == "agree" for d in other_dates if d.year)
    # type
    oa_t, cr_t = oa.get("type"), cr.get("type")
    row["openalex_type"], row["crossref_type"] = oa_t, cr_t
    p = _presence(oa_t, cr_t)
    if p:
        row["type_status"] = p
    else:
        a, b = OPENALEX_TYPE_MAP.get(str(oa_t)), CROSSREF_TYPE_MAP.get(str(cr_t))
        row["type_status"] = ("not_comparable" if a is None or b is None
                              else "agree" if a == b else "disagree")
    # authors
    oa_auth = oa.get("authorships") or []
    cr_auth = cr.get("author") or []
    row["n_authors_openalex"], row["n_authors_crossref"] = len(oa_auth), len(cr_auth)
    p = _presence(oa_auth, cr_auth)
    row["authors_count_status"] = p or ("agree" if len(oa_auth) == len(cr_auth) else "disagree")
    if p:
        row["authors_names_status"] = p
        row["author_positions_matched_share"] = None
    else:
        k = min(len(oa_auth), len(cr_auth))
        matched = sum(author_name_matches(oa_auth[i].get("display_name")
                                          or oa_auth[i].get("raw_author_name"),
                                          crossref_author_label(cr_auth[i])) for i in range(k))
        row["author_positions_matched_share"] = matched / k if k else None
        row["authors_names_status"] = ("agree" if k and matched == k
                                       and len(oa_auth) == len(cr_auth) else "disagree")
    oa_orcids = {o for a in oa_auth if (o := _orcid(a.get("orcid")))}
    cr_orcids = {o for a in cr_auth if (o := _orcid(a.get("ORCID")))}
    row["n_orcid_openalex"], row["n_orcid_crossref"] = len(oa_orcids), len(cr_orcids)
    p = _presence(oa_orcids, cr_orcids)
    row["orcids_status"] = p or ("agree" if oa_orcids == cr_orcids else "disagree")
    # OpenAlex also attaches ORCIDs through author disambiguation, so set equality is
    # strict; this flag records whether every publisher-deposited ORCID is in OpenAlex.
    row["crossref_orcids_subset_of_openalex"] = cr_orcids <= oa_orcids if cr_orcids else None
    # journal / ISSN / publisher
    cr_journal = (cr.get("container-title") or [None])[0]
    row["openalex_source_type"] = src.get("type")
    row["journal_status"], row["journal_similarity"] = compare_text(
        src.get("display_name"), cr_journal, threshold)
    oa_issn, cr_issn = _issns(src.get("issn")), _issns(cr.get("ISSN"))
    p = _presence(oa_issn, cr_issn)
    row["issn_status"] = p or ("agree" if oa_issn & cr_issn else "disagree")
    row["issn_sets_identical"] = (oa_issn == cr_issn) if not p else None
    a_pub = normalize_text(src.get("host_organization_name"))
    b_pub = normalize_text(cr.get("publisher"))
    p = _presence(a_pub, b_pub)
    if p:
        row["publisher_status"] = p
    else:
        assert a_pub is not None and b_pub is not None
        row["publisher_status"] = "agree" if (a_pub == b_pub or a_pub in b_pub
                                              or b_pub in a_pub) else "disagree"
    # references: different definitions -> completeness only, never "agree"
    oa_refs = oa.get("referenced_works_count")
    cr_refs = cr.get("reference-count", cr.get("references-count"))
    row["references_openalex"], row["references_crossref"] = oa_refs, cr_refs
    p = _presence(oa_refs or None, cr_refs or None)
    row["references_status"] = p or "not_comparable"
    return row
