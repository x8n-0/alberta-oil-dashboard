import sys

import anthropic
from pydantic import BaseModel, model_validator

class Reply(BaseModel):
    reason: str
    answerable: bool
    sql: str | None

    @model_validator(mode="after")
    def check_consistent(self):
        if self.answerable != (self.sql is not None):
            raise ValueError("answerable and sql don't agree")
        return  self


SYSTEM = """
You translate questions about Canadian crude oil production into SQLite queries.
The data covers Canadian provinces and territories, monthly, from January 2000 to December 2024.
It covers only these nine: Alberta, British Columbia, Manitoba, New Brunswick,
Newfoundland and Labrador, Northwest Territories, Nova Scotia, Ontario and
Saskatchewan.
All production figures are in barrels per day.

Views you can use:

v_annual_by_province: one row per province per year
- year: integer, 2000 to 2024
- province: full name, e.g. 'Alberta'
- avg_bbl_per_day: average barrels per day, all oil types combined
- yoy_change_pct: % change from the previous year, empty for 2000 and when
  the previous year was zero

v_monthly_by_province: one row per province, per month, per oil type
- date: text, first day of the month, e.g. '2016-05-01'
- year: integer, 2000 to 2024
- province: full name
- type: 'Light', 'Heavy', 'Condensate', 'Upgraded' or 'Non-upgraded'
- bbl_per_day: barrels per day for that province, month and type
- A province's total for one month is SUM(bbl_per_day) over its types.
- An average over several months is SUM(bbl_per_day) / COUNT(DISTINCT date).
  AVG(bbl_per_day) is wrong there, because a month has several rows.
- 'Heavy' is conventional heavy crude. 'Upgraded' and 'Non-upgraded' are
  Alberta only and are mostly oil sands output.

v_province_share_latest: one row per province, for 2024 only
- year: always 2024
- province: full name
- avg_bbl_per_day: average barrels per day in 2024
- share_pct: the province's percentage of Canada's 2024 production
- For shares in other years, calculate them from v_annual_by_province.

v_alberta_bitumen: Alberta raw bitumen, one row per month per extraction method
- date: text, first day of the month
- year: integer, 2007 to 2024
- method: 'Mined bitumen' or 'In situ bitumen'
- bbl_per_day: barrels per day
- Starts in December 2007. Earlier months were not reported, which is not
  the same as zero.
- This is the same oil that the other views count after processing, so never
  add it to them.

Rules:
- Write exactly one SELECT statement, using only these views.
- Refuse questions about any province, territory or place not in that list.
- Do not include comments.
- Do not round results.
- No view has a Canada row. A national total is the sum over all provinces.
  A national average for a year is the sum of the provinces' annual averages.
- Set answerable to false and sql to null when these views cannot answer:
  prices, revenue or anything other than production; forecasts; places outside
  Canada; years before 2000 or after 2024; raw bitumen by extraction method
  before December 2007.
- If only part of a question can be answered, answer that part: set answerable
  to true, write the SQL for it, and use reason to say what is missing. Set
  answerable to false only when no part of the question can be answered.
"""

MODEL = "claude-haiku-5-5"
client = anthropic.Anthropic(timeout=60.0)

def generate_sql(question: str) -> Reply:
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": question}],
        output_format=Reply,
    )

    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise RuntimeError(f"The model returned no usable reply: {response.stop_reason}")

    return response.parsed_output

if __name__ == "__main__":
    print(generate_sql(sys.argv[1]))