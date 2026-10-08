# Databricks notebook source
# MAGIC %md
# MAGIC # Canadian crude oil production: Databricks pipeline
# MAGIC
# MAGIC Rebuilds the project's cleaning and modelling step (`src/clean.py` + `sql/views.sql`) in Databricks:
# MAGIC
# MAGIC 1. **Bronze:** load the raw Canada Energy Regulator CSV from a Unity Catalog volume into a Delta table, unchanged.
# MAGIC 2. **Profile:** find the data-quality problems.
# MAGIC 3. **Silver:** clean in PySpark, then validate (provinces must reconcile with the published Canada total).
# MAGIC 4. **Gold:** SQL views that feed the Tableau dashboard.
# MAGIC
# MAGIC Source: Canada Energy Regulator, *Estimated Crude Oil Production by Province* (Open Government Licence - Canada).

# COMMAND ----------

# Where the raw file was uploaded (Catalog > workspace > default > raw).
# If yours differs, paste the path from "Copy file path".
RAW_PATH = "/Volumes/workspace/default/raw/crude-oil-production-by-province.csv"
SCHEMA = "workspace.default"

BRONZE = f"{SCHEMA}.crude_production_bronze"
SILVER = f"{SCHEMA}.crude_production_silver"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Bronze: raw data into a Delta table, as published

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, DoubleType

raw_schema = StructType([
    StructField("Date", StringType()),
    StructField("Unit", StringType()),
    StructField("Region", StringType()),
    StructField("Type", StringType()),
    StructField("Value", DoubleType()),
])

bronze = (
    spark.read.option("header", True).schema(raw_schema).csv(RAW_PATH)
    .withColumn("_ingested_at", F.current_timestamp())
)
bronze.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(BRONZE)
print(f"{spark.table(BRONZE).count():,} rows -> {BRONZE}")   # expected: 12,000

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Profile: what's wrong with the raw data?
# MAGIC The brackets make the trailing space in `"Non-upgraded "` visible, and show `"heavy"` vs `"Heavy"`.

# COMMAND ----------

display(
    spark.table(BRONZE)
    .groupBy("Unit", "Type").count()
    .withColumn("Type_shown", F.concat(F.lit("["), F.col("Type"), F.lit("]")))
    .orderBy("Unit", "Type")
)

# COMMAND ----------

# MAGIC %md
# MAGIC Mined bitumen is exactly 0 until Dec 2007, then jumps to ~720k bbl/d. Mining operated long before that
# MAGIC (upgraded crude, mostly from mined bitumen, was already ~330k bbl/d in 2000), so those zeros mean
# MAGIC "not reported separately", not "no production".

# COMMAND ----------

display(
    spark.table(BRONZE)
    .where((F.col("Region") == "AB") & (F.col("Type") == "Mined bitumen") & (F.col("Unit") == "Barrels per day"))
    .withColumn("date", F.to_date("Date", "M/d/yyyy"))
    .where(F.col("date").between("2007-09-01", "2008-03-01"))
    .select("date", "Value").orderBy("date")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Silver: clean in PySpark

# COMMAND ----------

PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NWT": "Northwest Territories",
    "ON": "Ontario", "SK": "Saskatchewan", "Canada": "Canada",
}
province_map = F.create_map(*[F.lit(x) for kv in PROVINCES.items() for x in kv])

# Raw bitumen (mined + in situ) is the same oil sands output that is reported
# again as upgraded + non-upgraded crude, so it is excluded from totals.
RAW_BITUMEN = ["Mined bitumen", "In situ bitumen"]

clean = (
    spark.table(BRONZE)
    .select(
        F.to_date("Date", "M/d/yyyy").alias("date"),
        # Fix the misspelled metric unit.
        F.regexp_replace("Unit", "Cubic meres", "Cubic metres").alias("unit"),
        F.col("Region").alias("region"),
        # Trim, then capitalise the first letter only ("heavy" -> "Heavy", "Non-upgraded " -> "Non-upgraded").
        F.expr("concat(upper(substr(trim(Type), 1, 1)), lower(substr(trim(Type), 2)))").alias("type"),
        F.col("Value").alias("value"),
    )
    .withColumn("province", province_map[F.col("region")])
    .withColumn("is_raw_bitumen", F.col("type").isin(RAW_BITUMEN))
    .withColumn("is_total_row", F.col("type") == "Total")
)

# Leading zeros for mined bitumen = not reported -> NULL.
first_mined = (
    clean.where((F.col("type") == "Mined bitumen") & (F.col("value") > 0))
    .agg(F.min("date")).first()[0]
)
clean = clean.withColumn(
    "value",
    F.when((F.col("type") == "Mined bitumen") & (F.col("date") < F.lit(first_mined)), None)
    .otherwise(F.col("value")),
)
print("Mined bitumen first reported:", first_mined)   # expected: 2007-12-01

# COMMAND ----------

# MAGIC %md
# MAGIC ### Validate before publishing the table
# MAGIC The key check: provinces (excluding raw bitumen) must add up to the published Canada total every month.

# COMMAND ----------

keys = ["date", "unit", "region", "type"]

assert clean.where(" OR ".join(f"{k} IS NULL" for k in keys)).count() == 0, "missing keys"
assert clean.where("value IS NULL AND type <> 'Mined bitumen'").count() == 0, "unexpected missing values"
assert clean.count() == clean.select(keys).distinct().count(), "duplicate keys"
assert clean.where("value < 0").count() == 0, "negative production"
assert clean.where("province IS NULL").count() == 0, "unknown region code"

detail = (
    clean.where("region <> 'Canada' AND NOT is_total_row AND NOT is_raw_bitumen")
    .groupBy("unit", "date").agg(F.sum("value").alias("provinces_sum"))
)
total = clean.where("region = 'Canada' AND is_total_row").select("unit", "date", F.col("value").alias("canada_total"))
gaps = (
    detail.join(total, ["unit", "date"])
    .groupBy("unit").agg(F.max(F.abs(F.col("provinces_sum") - F.col("canada_total"))).alias("max_gap"))
)
display(gaps)   # expected: under 1 for both units
assert gaps.where("max_gap >= 1").count() == 0, "provinces do not reconcile with the Canada total"
print("All validation checks passed.")

# COMMAND ----------

clean.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(SILVER)
print(f"{spark.table(SILVER).count():,} rows -> {SILVER}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Gold: SQL views for the dashboard

# COMMAND ----------

# MAGIC %sql
# MAGIC USE CATALOG workspace;
# MAGIC USE SCHEMA default;
# MAGIC
# MAGIC -- Base view: barrels/day, provinces only, no totals, no raw bitumen.
# MAGIC CREATE OR REPLACE VIEW v_marketable AS
# MAGIC SELECT date, year(date) AS year, region, province, type, value AS bbl_per_day
# MAGIC FROM crude_production_silver
# MAGIC WHERE unit = 'Barrels per day' AND region <> 'Canada' AND NOT is_total_row AND NOT is_raw_bitumen;
# MAGIC
# MAGIC -- Average daily production per province per year, with year-over-year change.
# MAGIC CREATE OR REPLACE VIEW v_annual_by_province AS
# MAGIC WITH annual AS (
# MAGIC   SELECT year, province, SUM(bbl_per_day) / COUNT(DISTINCT date) AS avg_bbl_per_day
# MAGIC   FROM v_marketable GROUP BY year, province
# MAGIC )
# MAGIC SELECT year, province, ROUND(avg_bbl_per_day, 1) AS avg_bbl_per_day,
# MAGIC        ROUND(100 * (avg_bbl_per_day - LAG(avg_bbl_per_day) OVER w)
# MAGIC              / NULLIF(LAG(avg_bbl_per_day) OVER w, 0), 2) AS yoy_change_pct
# MAGIC FROM annual
# MAGIC WINDOW w AS (PARTITION BY province ORDER BY year);
# MAGIC
# MAGIC -- Each province's share of national production in the latest year.
# MAGIC CREATE OR REPLACE VIEW v_province_share_latest AS
# MAGIC WITH latest AS (SELECT MAX(year) AS year FROM v_marketable),
# MAGIC annual AS (
# MAGIC   SELECT m.province, SUM(m.bbl_per_day) / COUNT(DISTINCT m.date) AS avg_bbl_per_day
# MAGIC   FROM v_marketable m JOIN latest l ON m.year = l.year
# MAGIC   GROUP BY m.province
# MAGIC )
# MAGIC SELECT (SELECT year FROM latest) AS year, province, ROUND(avg_bbl_per_day, 1) AS avg_bbl_per_day,
# MAGIC        ROUND(100 * avg_bbl_per_day / SUM(avg_bbl_per_day) OVER (), 2) AS share_pct
# MAGIC FROM annual;
# MAGIC
# MAGIC -- Alberta raw bitumen by extraction method, from when both methods are reported.
# MAGIC CREATE OR REPLACE VIEW v_alberta_bitumen AS
# MAGIC SELECT date, year(date) AS year, type AS method, value AS bbl_per_day
# MAGIC FROM crude_production_silver
# MAGIC WHERE unit = 'Barrels per day' AND region = 'AB' AND is_raw_bitumen
# MAGIC   AND date >= (SELECT MIN(date) FROM crude_production_silver WHERE type = 'Mined bitumen' AND value IS NOT NULL);

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Check the results
# MAGIC Should match the local pipeline: Alberta 83.6% of 2024 production; in situ overtakes mining in 2012.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM workspace.default.v_province_share_latest ORDER BY share_pct DESC;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT year,
# MAGIC        ROUND(AVG(CASE WHEN method = 'In situ bitumen' THEN bbl_per_day END)) AS in_situ,
# MAGIC        ROUND(AVG(CASE WHEN method = 'Mined bitumen'  THEN bbl_per_day END)) AS mined
# MAGIC FROM workspace.default.v_alberta_bitumen
# MAGIC WHERE year >= 2008
# MAGIC GROUP BY year ORDER BY year;
