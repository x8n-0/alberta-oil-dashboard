# Databricks notebook source
# MAGIC %md
# MAGIC # Crude oil production pipeline
# MAGIC CER estimated crude oil production by province (Open Government Licence - Canada).

# COMMAND ----------
from databricks.sdk.runtime import spark, display

RAW_PATH = "/Volumes/workspace/default/raw/crude-oil-production-by-province.csv"
SCHEMA = "workspace.default"
BRONZE = f"{SCHEMA}.crude_production_bronze"
SILVER = f"{SCHEMA}.crude_production_silver"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load raw data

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

bronze = spark.read.option("header", True).schema(raw_schema).csv(RAW_PATH)
bronze.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(BRONZE)
spark.table(BRONZE).count()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Explore

# COMMAND ----------

display(
    spark.table(BRONZE)
    .groupBy("Unit", "Type").count()
    .withColumn("Type_quoted", F.concat(F.lit("'"), "Type", F.lit("'")))
    .orderBy("Unit", "Type")
)

# COMMAND ----------

display(
    spark.table(BRONZE)
    .where("Region = 'AB' AND Type = 'Mined bitumen' AND Unit = 'Barrels per day'")
    .withColumn("date", F.to_date("Date", "M/d/yyyy"))
    .where(F.col("date").between("2007-09-01", "2008-03-01"))
    .select("date", "Value")
    .orderBy("date")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Clean
# MAGIC - "Non-upgraded " has a trailing space, SK uses "heavy" instead of "Heavy", unit is misspelled
# MAGIC - Mined + in situ bitumen double counts upgraded + non-upgraded, so it's excluded from totals
# MAGIC - Mined bitumen is 0 until Dec 2007 even though mining was running, so those zeros are treated as missing

# COMMAND ----------

provinces = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NWT": "Northwest Territories",
    "ON": "Ontario", "SK": "Saskatchewan", "Canada": "Canada",
}
province_map = F.create_map(*[F.lit(x) for pair in provinces.items() for x in pair])

clean = (
    spark.table(BRONZE)
    .select(
        F.to_date("Date", "M/d/yyyy").alias("date"),
        F.regexp_replace("Unit", "Cubic meres", "Cubic metres").alias("unit"),
        F.col("Region").alias("region"),
        F.expr("concat(upper(substr(trim(Type), 1, 1)), lower(substr(trim(Type), 2)))").alias("type"),
        F.col("Value").alias("value"),
    )
    .withColumn("province", province_map[F.col("region")])
    .withColumn("is_raw_bitumen", F.col("type").isin("Mined bitumen", "In situ bitumen"))
    .withColumn("is_total_row", F.col("type") == "Total")
)

first_mined = (
    clean.where("type = 'Mined bitumen' AND value > 0")
    .agg(F.min("date"))
    .first()[0]
)
clean = clean.withColumn(
    "value",
    F.when((F.col("type") == "Mined bitumen") & (F.col("date") < F.lit(first_mined)), None)
    .otherwise(F.col("value")),
)
first_mined

# COMMAND ----------

# MAGIC %md
# MAGIC ## Validate

# COMMAND ----------

keys = ["date", "unit", "region", "type"]

assert clean.where(" OR ".join(f"{k} IS NULL" for k in keys)).count() == 0
assert clean.where("value IS NULL AND type <> 'Mined bitumen'").count() == 0
assert clean.count() == clean.select(keys).distinct().count()
assert clean.where("value < 0").count() == 0
assert clean.where("province IS NULL").count() == 0

# provinces should add up to the published Canada total every month
detail = (
    clean.where("region <> 'Canada' AND NOT is_total_row AND NOT is_raw_bitumen")
    .groupBy("unit", "date")
    .agg(F.sum("value").alias("provinces_sum"))
)
total = clean.where("region = 'Canada' AND is_total_row").select("unit", "date", F.col("value").alias("canada_total"))
gaps = (
    detail.join(total, ["unit", "date"])
    .groupBy("unit")
    .agg(F.max(F.abs(F.col("provinces_sum") - F.col("canada_total"))).alias("max_gap"))
)
display(gaps)
assert gaps.where("max_gap >= 1").count() == 0

# COMMAND ----------

clean.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(SILVER)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Views

# COMMAND ----------

# MAGIC %sql
# MAGIC USE CATALOG workspace;
# MAGIC USE SCHEMA default;
# MAGIC
# MAGIC CREATE OR REPLACE VIEW v_marketable AS
# MAGIC SELECT date, year(date) AS year, region, province, type, value AS bbl_per_day
# MAGIC FROM crude_production_silver
# MAGIC WHERE unit = 'Barrels per day' AND region <> 'Canada' AND NOT is_total_row AND NOT is_raw_bitumen;
# MAGIC
# MAGIC CREATE OR REPLACE VIEW v_annual_by_province AS
# MAGIC WITH annual AS (
# MAGIC   SELECT year, province, SUM(bbl_per_day) / COUNT(DISTINCT date) AS avg_bbl_per_day
# MAGIC   FROM v_marketable
# MAGIC   GROUP BY year, province
# MAGIC )
# MAGIC SELECT year, province, ROUND(avg_bbl_per_day, 1) AS avg_bbl_per_day,
# MAGIC        ROUND(100 * (avg_bbl_per_day - LAG(avg_bbl_per_day) OVER w)
# MAGIC              / NULLIF(LAG(avg_bbl_per_day) OVER w, 0), 2) AS yoy_change_pct
# MAGIC FROM annual
# MAGIC WINDOW w AS (PARTITION BY province ORDER BY year);
# MAGIC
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
# MAGIC CREATE OR REPLACE VIEW v_alberta_bitumen AS
# MAGIC SELECT date, year(date) AS year, type AS method, value AS bbl_per_day
# MAGIC FROM crude_production_silver
# MAGIC WHERE unit = 'Barrels per day' AND region = 'AB' AND is_raw_bitumen
# MAGIC   AND date >= (SELECT MIN(date) FROM crude_production_silver WHERE type = 'Mined bitumen' AND value IS NOT NULL);

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM workspace.default.v_province_share_latest ORDER BY share_pct DESC;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT year,
# MAGIC        ROUND(AVG(CASE WHEN method = 'In situ bitumen' THEN bbl_per_day END)) AS in_situ,
# MAGIC        ROUND(AVG(CASE WHEN method = 'Mined bitumen' THEN bbl_per_day END)) AS mined
# MAGIC FROM workspace.default.v_alberta_bitumen
# MAGIC WHERE year >= 2008
# MAGIC GROUP BY year
# MAGIC ORDER BY year;
