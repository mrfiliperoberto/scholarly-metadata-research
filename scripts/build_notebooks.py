"""Build the two thin notebooks (logic stays in src/) and optionally execute them.

Source notebooks are written without outputs to ``projects/*/notebooks/``.
With ``--execute`` they are run headlessly and the executed copies (which contain
real-data numbers) are written to ``local/executed_notebooks/`` (git-ignored).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]

P1 = [
    ("md", "# Open Science Research Landscape: Brazil and Canada (2015–2025)\n\n"
           "**1. Introduction.** Reproducible, descriptive bibliometric analysis using OpenAlex. "
           "Independent portfolio work, not endorsed by OpenAlex, the University of Ottawa or "
           "the ScholCommLab. All logic lives in `src/oa_bc/`; this notebook only calls it."),
    ("md", "**2. Research question.** How has scholarly production related to open science "
           "evolved in Brazil and Canada between 2015 and 2025, by institutional affiliation?\n\n"
           "Operationally, the corpus consists of works retrieved by open-science search terms in "
           "titles and abstracts; it measures output matching these terms, not all open-science "
           "research (precision not yet validated; see Limitations)."),
    ("md", "**3. Sources.** OpenAlex API (CC0 data; see `DATA_RIGHTS_AUDIT.md` for the "
           "Terms-of-Service caveat). Query date: see the collection manifest below."),
    ("code", "import json\n\nimport pandas as pd\n\nfrom oa_bc import CONFIG_PATH, DATA_DIR, "
             "PROCESSED_V2_DIR, TABLES_V2_DIR, analysis\n"
             "from oa_bc.config import build_filter, load_config\n"
             "from oa_bc.pipeline import load_tables\n\ncfg = load_config(CONFIG_PATH)"),
    ("md", "**4. Methodology.** Core search strategy and filters (see `RESEARCH_METHODOLOGY.md`)."),
    ("code", "print(cfg.core.expression)\nprint(build_filter(cfg, cfg.core))"),
    ("md", "**5. Collection.** Collection is run by `python -m oa_bc.pipeline collect` (not from "
           "the notebook, to avoid accidental API use). Manifest:"),
    ("code", "manifest = json.loads((DATA_DIR / 'raw' / 'core' / 'manifest.json').read_text("
             "'utf-8'))\nkeys = ['started_at', 'paging_mode', 'records_written',\n"
             "        'total_count_reported', 'truncated_by_cap']\n{k: manifest[k] for k in keys}"),
    ("md", "**6. Processing.** `python -m oa_bc.pipeline recover` fetches complete authorship "
           "lists for works truncated at 100 authorships in list responses (ISS-01); "
           "`python -m oa_bc.pipeline process` then builds the corrected (v2) tables. The "
           "first-version tables are kept in `data/processed/` for traceability."),
    ("code", "t = load_tables(PROCESSED_V2_DIR)\nt.works.shape"),
    ("code", "pd.read_csv(PROCESSED_V2_DIR / 'authorship_recovery_audit.csv')[\n"
             "    ['work_id', 'n_authorships_list', 'n_authorships_single', 'country_group_list',\n"
             "     'country_group_full']]"),
    ("md", "**7. Validation.** Data-quality indicators (denominator: unique works)."),
    ("code", "json.loads((PROCESSED_V2_DIR / 'quality_report.json').read_text('utf-8'))"),
    ("md", "**8. Analysis.**"),
    ("code", "analysis.country_totals(t.works)"),
    ("code", "analysis.counts_by_year(t.works, range(2015, 2026))"),
    ("code", "analysis.collaboration_summary(t.works)"),
    ("code", "oa = analysis.oa_status_distribution(t.works)\n"
             "oa.pivot(index='oa_status', columns='country', values='share').round(3)"),
    ("code", "analysis.citation_summary(t.works)"),
    ("code", "pd.read_csv(TABLES_V2_DIR / 'sensitivity.csv')"),
    ("md", "**9. Results.** Corrected figures are in `figures/v2/`; narrative in "
           "`reports/RESULTS.md`; v1→v2 changes in `reports/ISS_01_SUMMARY.md`."),
    ("md", "**10. Limitations.** Search-based corpus (not exhaustive), full counting, "
           "citation-window effects, OpenAlex coverage and institution matching. See "
           "`docs/LIMITATIONS.md`."),
    ("md", "**11. References.** Priem, J., Piwowar, H., & Orr, R. (2022). OpenAlex: A "
           "fully-open index of scholarly works, authors, venues, institutions, and concepts. "
           "arXiv:2205.01833. OpenAlex documentation: https://help.openalex.org/"),
]

P2 = [
    ("md", "# DOI Metadata Quality Audit: OpenAlex vs Crossref\n\n**1. Introduction.** "
           "Field-level comparison of the same DOIs in two sources. Independent portfolio work, "
           "not endorsed by OpenAlex, Crossref, the University of Ottawa or the ScholCommLab. "
           "Logic lives in `src/cr_audit/`."),
    ("md", "**2. Research question.** How complete and consistent are selected bibliographic "
           "fields across OpenAlex and Crossref for the same DOI records?"),
    ("md", "**3. Sources.** OpenAlex API (single-work lookups) and Crossref REST API "
           "(public pool). Abstracts are never stored (whitelist + guard)."),
    ("code", "import json\n\nimport pandas as pd\n\nfrom cr_audit import DATA_DIR, REPORTS_DIR\n"
             "from cr_audit.metrics import coverage, field_metrics"),
    ("md", "**4. Methodology.** Stratified sample of 100 DOIs (seed 20261216); comparison "
           "rules in `RESEARCH_METHODOLOGY.md` and `docs/DECISIONS.md`."),
    ("code", "pd.read_csv(DATA_DIR / 'processed' / 'sample_allocation.csv')"),
    ("md", "**5. Collection.** Run by `python -m cr_audit.pipeline fetch`. Metadata:"),
    ("code", "json.loads((DATA_DIR / 'raw' / 'fetch_meta.json').read_text('utf-8'))"),
    ("md", "**6. Processing.** `python -m cr_audit.pipeline compare` builds the comparison "
           "table."),
    ("code", "comp = pd.read_csv(DATA_DIR / 'processed' / 'comparison.csv')\ncomp.shape"),
    ("md", "**7. Validation.** Coverage (denominator: all sampled DOIs) and registration "
           "agencies of DOIs absent from Crossref."),
    ("code", "coverage(comp)"),
    ("code", "comp.loc[~comp.found_crossref, ['doi', 'crossref_agency']]"),
    ("md", "**8. Analysis.** Completeness (denominator: found in both) and agreement "
           "(denominator: field present in both and comparable)."),
    ("code", "cols = ['field', 'completeness_openalex', 'completeness_crossref',\n"
             "        'n_comparable', 'agreement_rate', 'agreement_rate_lenient']\n"
             "field_metrics(comp)[cols].round(3)"),
    ("code", "pd.read_csv(REPORTS_DIR / 'generated' / 'tables' / 'type_crosstab.csv')"),
    ("md", "**9. Results.** See `reports/RESULTS.md` and `figures/`."),
    ("md", "**10. Limitations.** n = 100; DOIs sampled from OpenAlex only; rule-dependent "
           "agreement; non-equivalent fields (publisher, references). Differences are not "
           "errors."),
    ("md", "**11. References.** Crossref REST API documentation: "
           "https://www.crossref.org/documentation/retrieve-metadata/rest-api/ ; OpenAlex "
           "documentation: https://help.openalex.org/ ; Priem et al. (2022), arXiv:2205.01833."),
]


def build(cells: list[tuple[str, str]]) -> nbformat.NotebookNode:
    nb = new_notebook()
    nb.cells = [new_markdown_cell(s) if k == "md" else new_code_cell(s) for k, s in cells]
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3",
                                 "language": "python"}
    return nb


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--only", choices=["p1", "p2"], help="build a single project's notebook")
    args = parser.parse_args()
    targets = {
        ROOT / "projects/openalex_brazil_canada/notebooks/openalex_brazil_canada.ipynb": P1,
        ROOT / "projects/crossref_metadata_audit/notebooks/crossref_metadata_audit.ipynb": P2,
    }
    if args.only:
        keep = "openalex_brazil_canada" if args.only == "p1" else "crossref_metadata_audit"
        targets = {k: v for k, v in targets.items() if k.stem == keep}
    for path, cells in targets.items():
        nb = build(cells)
        nbformat.write(nb, path)
        print(f"wrote {path.relative_to(ROOT)}")
        if args.execute:
            NotebookClient(nb, timeout=300, kernel_name="python3",
                           resources={"metadata": {"path": str(path.parent)}}).execute()
            out = ROOT / "local" / "executed_notebooks" / path.name
            out.parent.mkdir(parents=True, exist_ok=True)
            nbformat.write(nb, out)
            print(f"executed -> {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
