-- marketable = excludes raw bitumen, which double counts upgraded + non-upgraded
DROP VIEW IF EXISTS v_marketable;
CREATE VIEW v_marketable AS
SELECT date, CAST(strftime('%Y', date) AS INTEGER) AS year, region, province, type, value AS bbl_per_day
FROM production
WHERE unit = 'Barrels per day'
  AND region <> 'Canada'
  AND is_total_row = 0
  AND is_raw_bitumen = 0;

DROP VIEW IF EXISTS v_monthly_by_province;
CREATE VIEW v_monthly_by_province AS
SELECT date, year, province, type, bbl_per_day
FROM v_marketable;

DROP VIEW IF EXISTS v_annual_by_province;
CREATE VIEW v_annual_by_province AS
WITH annual AS (
    SELECT year, province, SUM(bbl_per_day) / COUNT(DISTINCT date) AS avg_bbl_per_day
    FROM v_marketable
    GROUP BY year, province
)
SELECT year, province, ROUND(avg_bbl_per_day, 1) AS avg_bbl_per_day,
       ROUND(100.0 * (avg_bbl_per_day - LAG(avg_bbl_per_day) OVER w)
             / NULLIF(LAG(avg_bbl_per_day) OVER w, 0), 2) AS yoy_change_pct
FROM annual
WINDOW w AS (PARTITION BY province ORDER BY year);

DROP VIEW IF EXISTS v_province_share_latest;
CREATE VIEW v_province_share_latest AS
WITH latest AS (SELECT MAX(year) AS year FROM v_marketable),
annual AS (
    SELECT m.province, SUM(m.bbl_per_day) / COUNT(DISTINCT m.date) AS avg_bbl_per_day
    FROM v_marketable m JOIN latest l ON m.year = l.year
    GROUP BY m.province
)
SELECT (SELECT year FROM latest) AS year, province, ROUND(avg_bbl_per_day, 1) AS avg_bbl_per_day,
       ROUND(100.0 * avg_bbl_per_day / SUM(avg_bbl_per_day) OVER (), 2) AS share_pct
FROM annual
ORDER BY share_pct DESC;

DROP VIEW IF EXISTS v_alberta_bitumen;
CREATE VIEW v_alberta_bitumen AS
SELECT date, CAST(strftime('%Y', date) AS INTEGER) AS year, type AS method, value AS bbl_per_day
FROM production
WHERE unit = 'Barrels per day' AND region = 'AB' AND is_raw_bitumen = 1
  AND date >= (SELECT MIN(date) FROM production
               WHERE type = 'Mined bitumen' AND value IS NOT NULL);
