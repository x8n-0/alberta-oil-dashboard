"""Clean the CER crude oil production CSV and load it into SQLite."""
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

# mined + in situ bitumen double counts upgraded + non-upgraded
RAW_BITUMEN = {"Mined bitumen", "In situ bitumen"}


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=str.lower)
    df["date"] = pd.to_datetime(df["date"], format="%m/%d/%Y")
    df["type"] = df["type"].str.strip().str.capitalize()
    df["unit"] = df["unit"].replace({"Cubic meres per day": "Cubic metres per day"})
    df["province"] = df["region"].map(PROVINCES)
    df["is_raw_bitumen"] = df["type"].isin(RAW_BITUMEN)
    df["is_total_row"] = df["type"].eq("Total")
    # mined bitumen is 0 until Dec 2007 (not reported yet), treat as missing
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
    # provinces should add up to the Canada total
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
