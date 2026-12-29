import pytest

from answer import format_answer
from ask import Reply
from run_sql import QueryResult

SQL = "SELECT 1"
ANSWERABLE = Reply(reason="my reason", answerable=True, sql=SQL)


def test_refused():
    reply = Reply(reason="prices are not in the data", answerable=False, sql=None)
    text = format_answer(reply, None)
    assert "I can't answer that from this data" in text
    assert "prices are not in the data" in text


def test_sql_error():
    text = format_answer(ANSWERABLE, QueryResult([], [], error="SQL error: no such column"))
    assert "Something went wrong running the query" in text
    assert "no such column" in text
    assert SQL in text


@pytest.mark.parametrize("rows", [[], [(None,)]])
def test_no_data(rows):
    text = format_answer(ANSWERABLE, QueryResult(["total"], rows))
    assert "No data found" in text
    assert "0" not in text


def test_rows():
    result = QueryResult(["province", "avg_bbl_per_day", "share_pct"], [("Alberta", 3588843.0, 83.6)])
    text = format_answer(ANSWERABLE, result)
    for expected in ["my reason", "province", "Alberta", "3,588,843.0", "83.60", SQL]:
        assert expected in text
    assert "rows are shown" not in text


def test_year_has_no_comma():
    text = format_answer(ANSWERABLE, QueryResult(["year"], [(2014,)]))
    assert "2014" in text
    assert "2,014" not in text


def test_tiny_number_is_not_shown_as_zero():
    text = format_answer(ANSWERABLE, QueryResult(["share_pct"], [(0.00028,)]))
    assert "0.00028" in text


def test_truncated():
    text = format_answer(ANSWERABLE, QueryResult(["year"], [(2014,)], truncated=True))
    assert "first 200 rows" in text
