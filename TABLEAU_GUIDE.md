# Building the dashboard in Tableau Public

Install **Tableau Public** (free desktop app) from https://public.tableau.com and sign in with a free account. Run `uv run python src/export.py` first so the CSVs exist.

## 1. Connect the data
- Connect -> **Text file** -> `data/processed/tableau/monthly_by_province.csv`.
- Add the other three CSVs as separate data sources (Data -> New Data Source):
  - `annual_by_province.csv`
  - `province_share_latest.csv`
  - `alberta_bitumen.csv`
- Check that `date` is a Date and `bbl_per_day` is a Number.

## 2. Sheets (aim for 4)
1. **Headline numbers** (`province_share_latest`):
   - Show total Canadian production in the latest year as a large number, and Alberta's share %.
   - Use Text marks, big font.
2. **Production over time** (`monthly_by_province`):
   - `date` (continuous month) on Columns, `SUM(bbl_per_day)` on Rows, `province` on Colour.
   - Add a `province` filter and a `type` filter and show them.
3. **Share by province** (`province_share_latest`):
   - Horizontal bar chart, `province` sorted by `share_pct` descending.
   - Label each bar with `share_pct`.
4. **Alberta oil sands: mined vs in situ** (`alberta_bitumen`):
   - Area or line chart, `date` vs `bbl_per_day`, `method` on Colour.
   - Optional: year-over-year change from `annual_by_province` as a bar chart with positive and negative colours.

## 3. Dashboard
- Size: Automatic, or Fixed at 1200 x 800.
- Layout: headline numbers across the top, the time series big in the middle, the share bar and the oil sands chart underneath.
- Make one filter (province) apply to all sheets that use it (filter menu -> Apply to Worksheets).

## 4. Accessibility and usability
Your AWE coordinator asked about this, so be ready to talk about it.
- Use a colourblind-safe palette (Format -> Colour -> "Color Blind" palette).
- Add clear titles that say the takeaway (e.g. "Alberta produces 84% of Canada's crude oil").
- Label axes with units (barrels per day) and format numbers as thousands or millions.
- Write tooltips in plain English (e.g. "Alberta, Dec 2024: 4.29M bbl/d").
- Add a short source note: "Source: Canada Energy Regulator, Open Government Licence".

## 5. Publish
- File -> Save to Tableau Public. Copy the link into README.md.
- Push this repo to GitHub (public) when you're ready. Ask Claude if you'd like help with that.

Then tell Claude the link, and the resume bullet and Tableau skill can be added.
