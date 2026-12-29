# Canadian Crude Oil Production Dashboard

An interactive Tableau dashboard of Canada's crude oil production by province and crude type (2000-2024). The data is cleaned and modelled in Python (Pandas) and SQL (SQLite).

**Dashboard:** https://public.tableau.com/app/profile/samuel.yoma/viz/Productionovertime/Dashboard1

## Ask the data
A command-line assistant answers questions about this data by having Claude write SQL, then running it against the database. See [assistant/README.md](assistant/README.md).

## Data
Canada Energy Regulator, *Estimated Crude Oil Production by Province*, Open Government Licence - Canada.
- Dataset page: https://open.canada.ca/data/en/dataset/f83f252c-bb16-439d-8441-5a4157b924fd
- Coverage: monthly from Jan 2000 to Dec 2024, in cubic metres per day and barrels per day, by province and crude type.
- 12,000 rows.

## Pipeline
```
data/raw/*.csv  ->  src/clean.py  ->  data/processed/oil.db (SQLite)
                                  ->  sql/views.sql  ->  src/export.py  ->  data/processed/tableau/*.csv  ->  Tableau Public
```

```bash
uv sync
uv run python src/clean.py    # clean, validate, load into SQLite
uv run python src/export.py   # build SQL views, export CSVs for Tableau
```

## Data cleaning findings
- **Inconsistent labels:**
  - `"Non-upgraded "` had a trailing space.
  - Saskatchewan's heavy oil was labelled `"heavy"` (lowercase) while other provinces use `"Heavy"`.
  - The metric unit was misspelled (`"Cubic meres per day"`).
- **Double counting in Alberta:** oil sands output is reported twice: as raw bitumen (mined + in situ) and as upgraded + non-upgraded crude. Summing every row overstates national production by about 3.8M bbl/d. Excluding the raw-bitumen rows makes the provinces reconcile with the published Canada total to within 0.5 bbl/d in every month. `clean.py` asserts this on every run.
- **Missing data recorded as zero:** mined bitumen is exactly 0 for every month before Dec 2007, then appears at about 720k bbl/d. Mining operated long before that (upgraded crude, mostly from mined bitumen, was already about 330k bbl/d in 2000), so the zeros mean "not reported separately". `clean.py` converts them to missing values, and the oil sands view starts in Dec 2007.
- **Units:** the barrels-to-m³ ratio isn't a constant 6.29 across rows, so the dashboard uses the barrels-per-day series as published instead of converting.

## SQL views (`sql/views.sql`)
| View | Purpose |
|---|---|
| `v_marketable` | Base view: barrels/day, provinces only, no totals, no raw bitumen |
| `v_monthly_by_province` | Monthly time series by province and crude type |
| `v_annual_by_province` | Average daily production per year, with year-over-year % change (window function) |
| `v_province_share_latest` | Each province's share of national production in the latest year |
| `v_alberta_bitumen` | Alberta raw bitumen by extraction method (mined vs in situ), Dec 2007 onward |

## Early findings (2024)
- Alberta produced 83.6% of Canada's crude (about 4.29M bbl/d), followed by Saskatchewan at 8.8% and Newfoundland and Labrador at 4.1%.
- Alberta's production dipped 4.9% in 2020 and recovered 8.1% in 2021.
- Saskatchewan's output has trended down since its 2014 peak.
