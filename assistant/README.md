# Ask the oil data

A command-line assistant that answers questions about Canadian crude oil production from 2000 to 2024. Claude (`claude-haiku-5-5`) turns the question into SQL, and the code runs it and prints the figures with the query.

## Example

```
> uv run --env-file .env python assistant/answer.py "Which three provinces produced the most in 2024?"

Ranks provinces by their 2024 average barrels per day using the 2024 annual view and returns the top three.

province                   avg_bbl_per_day
-------------------------  ---------------
Alberta                        4,288,179.1
Saskatchewan                     452,129.7
Newfoundland and Labrador        208,897.6

SQL: SELECT province, avg_bbl_per_day FROM v_annual_by_province WHERE year = 2024 ORDER BY avg_bbl_per_day DESC LIMIT 3
```

## How it works

```
question -> Claude writes SQL -> safety checks -> read-only database -> code prints the figures
```

The model returns three things: a reason, whether the question can be answered, and the SQL. It never writes the numbers in the table; those come straight from the database. The reason above the table is the model's own text, and it says what's missing when only part of a question can be answered.

## Safety

- The database connection is read-only.
- A query must start with `SELECT` or `WITH`.
- Only one statement can run at a time.
- At most 200 rows are returned, and a longer result says it was cut off.
- A query is stopped after 5 seconds.
- Every query and refusal is logged to `assistant/logs/queries.jsonl` with the question, SQL, row count and any error.

## Results

**14 of 14 on the held-out test set**, run once.

| Dev run | Change to the prompt | Score |
|---|---|---|
| 1 | Baseline | 24 of 26 |
| 2 | List the provinces and territories in the data | 25 of 26 |
| 3 | Answer the answerable part of a question | 26 of 26 |

The dev scores are not a measure of accuracy, because the prompt was changed in response to dev failures. Details are in [RESULTS.md](RESULTS.md).

## What went wrong and how it was fixed

**A place that isn't in the data.** Asked about Quebec's 2015 production, the model wrote a query for Quebec, which returned no rows. It should have said the data can't answer. The fix was to list the nine provinces and territories in the prompt and tell the model to refuse any other place. The prompt doesn't name Quebec, and a similar test question about Yukon passed.

**A question that was only half answerable.** Asked for Alberta's production and oil price in 2020, the model refused the whole question, because the prompt told it to refuse questions about prices. The fix was a general rule: answer the part the data covers, and use the reason to say what's missing. A question about the 2017 oil price alone was still refused.

## Limits

- The questions and the prompt were written by the same people, with AI assistance for both. The test set shows the assistant handles new questions like these, not anything a stranger might ask.
- The first 10 test questions were written before the prompt, and whoever wrote the prompt had seen them. It was not tuned on test results.
- One of those questions says "conventional heavy crude", and the prompt explains which type that is.
- With 14 questions, one miss is about 7 percentage points.
- Very small 2024 shares show as 0.00. New Brunswick's is about 0.0003%, but the view `v_province_share_latest` rounds to 2 decimals. It was left unchanged so the test result still describes this version.
- Scoring checks only the first column of the expected answer. For ranking questions, that is the name or year, not the figure beside it.

## How to run it

```bash
uv sync
```

Add `ANTHROPIC_API_KEY=your-key` to a `.env` file in the project folder. Then, from that folder:

```bash
# ask a question
uv run --env-file .env python assistant/answer.py "What was Alberta's average daily production in 2020?"

# run the tests (no API calls)
uv run pytest assistant

# check the question set (no API calls)
uv run python assistant/check_questions.py

# score the model on the dev questions (billed API calls)
uv run --env-file .env python assistant/score.py
```

The recorded test result came from `score.py --split test`. Running it again is possible, but after any change based on its results, the test set is no longer held out.
