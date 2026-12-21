"""Paths and study settings shared by every step."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SQL = ROOT / "sql"
TABLES = ROOT / "results" / "tables"
FIGURES = ROOT / "results" / "figures"
CHARLSON = ROOT / "reference" / "charlson_icd10.csv"
DB = DATA / "readmissions.duckdb"

SEED = 42
DATA_START, DATA_END = "2022-01-01", "2024-12-31"
INDEX_START = "2023-01-01"   # leaves 12 months to look back for diagnoses

CONDITIONS = ["mi", "chf", "pvd", "cvd", "dementia", "copd", "rheumatic",
              "peptic_ulcer", "mild_liver", "diabetes", "diabetes_comp",
              "hemiplegia", "renal", "cancer", "severe_liver", "metastatic", "hiv"]
