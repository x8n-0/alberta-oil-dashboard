"""Clean the CER crude oil production data and load it into SQLite.

Reads data/raw/crude-oil-production-by-province.csv (Canada Energy Regulator,
Estimated Crude Oil Production by Province) and writes:
  data/processed/production_clean.csv
  data/processed/oil.db   (table: production)

Run: uv run python src/clean.py
"""
from pathlib import Path
import sqlite3

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "crude-oil-production-by-province.csv"
OUT_CSV = ROOT / "data" / "processed" / "production_clean.csv"
OUT_DB = ROOT / "data" / "processed" / "oil.db"

PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NWT": "Northwest Territories",
    "ON": "Ontario", "SK": "Saskatchewan", "Canada": "Canada",
}

# Raw bitumen (mined + in situ) is the same oil sands output that is reported
# again as upgraded + non-upgraded crude, so it is excluded from totals.
RAW_BITUMEN = {"Mined bitumen", "In situ bitumen"}


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=str.lower)
    df["date"] = pd.to_datetime(df["date"], format="%m/%d/%Y")
    # Label fixes found while profiling: a trailing space ("Non-upgraded "),
    # inconsistent case ("heavy" vs "Heavy"), and a misspelled unit.
    df["type"] = df["type"].str.strip().str.capitalize()
    df["unit"] = df["unit"].replace({"Cubic meres per day": "Cubic metres per day"})
    df["province"] = df["region"].map(PROVINCES)
    df["is_raw_bitumen"] = df["type"].isin(RAW_BITUMEN)
    df["is_total_row"] = df["type"].eq("Total")
    # Mined bitumen is reported as exactly 0 until Dec 2007, then jumps to
    # ~720k bbl/d. Mining was operating long before that (upgraded crude,
    # mostly from mined bitumen, was already ~330k bbl/d in 2000), so these
    # leading zeros mean "not reported separately", not "no production".
    first_mined = df.loc[(df["type"] == "Mined bitumen") & (df["value"] > 0), "date"].min()
    not_reported = (df["type"] == "Mined bitumen") & (df["date"] < first_mined)
    df.loc[not_reported, "value"] = pd.NA
    return df


def validate(df: pd.DataFrame) -> None:
    assert df[["date", "unit", "region", "type"]].notna().all().all(), "missing keys"
    assert df.loc[df["value"].isna(), "type"].eq("Mined bitumen").all(), "unexpected missing values"
    assert not df.duplicated(["date", "unit", "region", "type"]).any(), "duplicate keys"
    assert (df["value"].dropna() >= 0).all(), "negative production"
    assert df["province"].notna().all(), "unknown region code"
    # Provinces (excluding raw bitumen) must reconcile with the published Canada total.
    for unit, g in df.groupby("unit"):
        detail = g[(g.region != "Canada") & ~g.is_total_row & ~g.is_raw_bitumen].groupby("date").value.sum()
        total = g[(g.region == "Canada") & g.is_total_row].set_index("date").value
        gap = (detail - total).abs().max()
        assert gap < 1, f"{unit}: provinces differ from Canada total by {gap:.1f}"


def main() -> None:
    df = clean(pd.read_csv(RAW))
    validate(df)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    with sqlite3.connect(OUT_DB) as con:
        df.assign(date=df["date"].dt.strftime("%Y-%m-%d")).to_sql("production", con, if_exists="replace", index=False)
    print(f"{len(df):,} rows, {df.date.min():%b %Y} to {df.date.max():%b %Y} -> {OUT_DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
