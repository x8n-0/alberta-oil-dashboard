"""Score the assistant: uv run --env-file .env python assistant/score.py [--split test] [--limit 3]"""
import argparse
import json
import tomllib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from ask import MODEL, SYSTEM, generate_sql
from compare import includes_answer, is_correct
from run_sql import QueryResult, check_sql, log_query, run_query

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def score_question(q: dict) -> dict:
    record = {"id": q["id"], "category": q["category"], "question": q["text"],
              "outcome": None, "reply": None, "sql": None, "rows": None, "error": None}
    should_refuse = q.get("expect") == "refuse"

    try:
        reply = generate_sql(q["text"])
    except ValidationError as e:
        # the model replied, but badly, so it counts against the score
        record.update(outcome="wrong_answer", error=f"Invalid reply: {e}")
        return record
    except Exception as e:
        record.update(outcome="api_error", error=f"{type(e).__name__}: {e}")
        return record

    record.update(reply=reply.model_dump(), sql=reply.sql)

    if not reply.answerable:
        log_query(q["text"], None, QueryResult([], []))
        record["outcome"] = "correct" if should_refuse else "wrongly_refused"
        return record

    result = check_sql(reply.sql, q["text"])
    record.update(rows=result.rows, error=result.error)

    if should_refuse:
        record["outcome"] = "should_have_refused"
    elif result.error:
        record["outcome"] = "sql_error"
    else:
        gold = run_query(q["gold_sql"])  # run_query doesn't log
        if gold.error:
            raise RuntimeError(f"{q['id']}: gold query failed: {gold.error}")
        matches = includes_answer if q.get("match") == "includes" else is_correct
        correct = not result.truncated and matches(gold.rows, result.rows)
        record["outcome"] = "correct" if correct else "wrong_answer"
    return record


def save(path: Path, split: str, records: list[dict]):
    data = {"split": split, "model": MODEL, "prompt": SYSTEM, "results": records}
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def print_report(records: list[dict]):
    for r in records:
        print(f"{r['outcome']:<20} {r['id']}")
    print()

    failed_calls = sum(r["outcome"] == "api_error" for r in records)
    if failed_calls:
        print(f"incomplete: {failed_calls} of {len(records)} questions hit an API error")
        return

    total = Counter(r["category"] for r in records)
    right = Counter(r["category"] for r in records if r["outcome"] == "correct")
    print(f"Score: {right.total()} of {len(records)}")
    for category in total:
        print(f"  {category:<8} {right[category]} of {total[category]}")


def main():
    parser = argparse.ArgumentParser(description="Score the assistant")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--limit", type=int, help="only score the first N questions")
    args = parser.parse_args()

    with open(HERE / "questions.toml", "rb") as f:
        questions = [q for q in tomllib.load(f)["question"] if q["split"] == args.split]
    questions = questions[:args.limit]

    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{datetime.now():%Y-%m-%d-%H%M%S}.json"

    records = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(score_question, q) for q in questions]
        for n, future in enumerate(as_completed(futures), 1):
            record = future.result()
            records.append(record)
            save(path, args.split, records)  # after each one, so a crash keeps what finished
            print(f"[{n}/{len(questions)}] {record['outcome']:<20} {record['id']}", flush=True)

    # questions finish in any order, so put them back in the original order
    order = [q["id"] for q in questions]
    records.sort(key=lambda r: order.index(r["id"]))
    save(path, args.split, records)

    print()
    print_report(records)
    print(f"\nSaved to {path}")


if __name__ == "__main__":
    main()
