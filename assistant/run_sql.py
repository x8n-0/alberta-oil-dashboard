import sqlite3
import time
from pathlib  import Path
import json
from dataclasses import dataclass
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

MAX_ROWS = 200
TIMEOUT_SECONDS = 5

LOG_PATH = HERE / "logs" / "queries.jsonl"

@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool = False
    error: str | None = None

def log_query(question: str, sql: str | None, result: QueryResult):
    LOG_PATH.parent.mkdir(exist_ok=True)
    entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "sql": sql,
        "row_count": len(result.rows),
        "truncated": result.truncated,
        "error": result.error,
    }
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

def run_query(query: str) -> QueryResult:
    if not query.strip().upper().startswith(("SELECT", "WITH")):
        return QueryResult([], [], error="Invalid query start. Query does not start with SELECT or WITH")

    db_path = ROOT / "data" / "processed" / "oil.db"
    conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    cursor = conn.cursor()

    deadline = time.monotonic() + TIMEOUT_SECONDS
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)

    try:
        cursor.execute(query)
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS + 1)
        return QueryResult(columns, rows[:MAX_ROWS], truncated=len(rows) > MAX_ROWS)
    except sqlite3.Error as e:
        return QueryResult([], [], error=f"SQL error: {e}")
    finally:
        conn.close()

def check_sql(query: str, question: str) -> QueryResult:
    result = run_query(query)
    log_query(question, query, result)
    return result
