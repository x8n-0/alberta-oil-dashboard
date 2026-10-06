"""Create the SQL views and export each one as a CSV for Tableau Public.

Tableau Public can't read SQLite directly, so each view becomes a CSV in
data/processed/tableau/. Run after clean.py:  uv run python src/export.py
"""
from pathlib import Path
import sqlite3

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "oil.db"
VIEWS_SQL = ROOT / "sql" / "views.sql"
OUT_DIR = ROOT / "data" / "processed" / "tableau"

VIEWS = ["v_monthly_by_province", "v_annual_by_province", "v_province_share_latest", "v_alberta_bitumen"]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
        for view in VIEWS:
            df = pd.read_sql_query(f"SELECT * FROM {view}", con)
            df.to_csv(OUT_DIR / f"{view.removeprefix('v_')}.csv", index=False)
            print(f"{view}: {len(df):,} rows")


if __name__ == "__main__":
    main()
