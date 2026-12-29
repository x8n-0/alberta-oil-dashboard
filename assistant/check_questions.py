import tomllib
import sqlite3
import sys
from pathlib  import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def main():
    db_path = ROOT / "data" / "processed" / "oil.db"
    conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    cursor = conn.cursor()

    issues = []

    with open(HERE / "questions.toml", "rb") as f:
        data = tomllib.load(f)

    ids = []
    for q in data['question']:
        if not q["id"] in ids: ids.append(q["id"])
        else:
            issues.append(f"id {q["id"]} is not unique.")

        has_gold_sql = "gold_sql" in q
        has_expect = "expect" in q and q["expect"] == "refuse"
        if has_gold_sql == has_expect:
            issues.append(f"{q['id']}: needs either gold_sql or expect = 'refuse', not both or neither")

        if has_gold_sql:
            try: 
                cursor.execute(q["gold_sql"])
                rows = cursor.fetchall()
                print(f"{q['id']}: {rows}")
                if len(rows) < 1:
                    issues.append(f"{q['id']}: sql check failed to return any rows")
                elif any(value is None for row in rows for value in row):
                    issues.append(f"{q['id']}: answer contains None")
            except sqlite3.Error as e:
                issues.append(f"{q['id']}: SQL error: {e}")

    conn.close()

    if len(issues) == 0:
        print("All questions OK")
    else:
        for i in issues:
            print(i)
        sys.exit(1)


if __name__ == "__main__":
    main()
