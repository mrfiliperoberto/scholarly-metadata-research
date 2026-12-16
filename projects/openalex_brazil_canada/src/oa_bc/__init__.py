"""Project 1: Open Science research landscape, Brazil and Canada (OpenAlex)."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_DIR / "config" / "study.toml"
DATA_DIR = PROJECT_DIR / "data"
FIGURES_DIR = PROJECT_DIR / "figures"
REPORTS_DIR = PROJECT_DIR / "reports"

# ISS-01 corrected outputs ("v2"). The first-version outputs stay where they were
# (data/processed, reports/generated/tables, figures/*.png) and are never overwritten;
# Project 2 still reads data/processed/works.csv as its sampling frame.
RECOVERY_DIR = DATA_DIR / "raw" / "authorship_recovery"
PROCESSED_V2_DIR = DATA_DIR / "processed_v2"
TABLES_V2_DIR = REPORTS_DIR / "generated" / "tables_v2"
FIGURES_V2_DIR = FIGURES_DIR / "v2"
