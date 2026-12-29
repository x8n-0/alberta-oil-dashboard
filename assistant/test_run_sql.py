import json

import pytest
import run_sql


@pytest.fixture(autouse=True)
def temp_log(tmp_path, monkeypatch):
    monkeypatch.setattr(run_sql, "LOG_PATH", tmp_path / "queries.jsonl")


def read_log():
    lines = run_sql.LOG_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_normal_query():
    result = run_sql.check_sql(
        "SELECT avg_bbl_per_day FROM v_annual_by_province "
        "WHERE province = 'Alberta' AND year = 2020",
        "test",
    )
    assert result.error is None
    assert result.truncated is False
    assert result.columns == ["avg_bbl_per_day"]
    assert result.rows == [(3588843.0,)]


@pytest.mark.parametrize("sql", [
    "DROP TABLE production",
    "SELECT 1; SELECT 2",
    "WITH x AS (SELECT 1) DELETE FROM production",
    "PRAGMA table_info(production)",
])
def test_bad_query_is_rejected(sql):
    result = run_sql.check_sql(sql, "test")
    assert result.error is not None
    assert result.rows == []


def test_long_result_is_truncated():
    result = run_sql.check_sql("SELECT * FROM v_monthly_by_province", "test")
    assert result.error is None
    assert result.truncated is True
    assert len(result.rows) == run_sql.MAX_ROWS


def test_slow_query_times_out(monkeypatch):
    monkeypatch.setattr(run_sql, "TIMEOUT_SECONDS", 0.2)
    result = run_sql.check_sql(
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) "
        "SELECT COUNT(*) FROM c",
        "test",
    )
    assert result.error is not None
    assert result.rows == []


@pytest.mark.parametrize("sql, rejected", [
    ("SELECT 1", False),
    ("DROP TABLE production", True),
])
def test_one_log_line_per_query(sql, rejected):
    run_sql.check_sql(sql, "my question")
    entries = read_log()
    assert len(entries) == 1
    assert entries[0]["question"] == "my question"
    assert entries[0]["sql"] == sql
    assert (entries[0]["error"] is not None) is rejected
