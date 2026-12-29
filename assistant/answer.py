"""Ask a question: uv run --env-file .env python assistant/answer.py "your question" """
import sys

from pydantic import ValidationError

from ask import Reply, generate_sql
from run_sql import MAX_ROWS, QueryResult, check_sql, log_query


def format_value(value) -> str:
    if value is None:
        return "no data"
    if isinstance(value, float):
        # tiny figures would otherwise round to 0.00 and look like zero
        if value != 0 and abs(value) < 0.005:
            return f"{value:.2g}"
        # large figures get 1 decimal; small ones, such as percentages, get 2
        return f"{value:,.2f}" if abs(value) < 1000 else f"{value:,.1f}"
    # whole numbers are left alone, so the year 2014 doesn't become 2,014
    return str(value)


def format_table(columns: list[str], rows: list[tuple]) -> str:
    cells = [[format_value(v) for v in row] for row in rows]
    widths = [max(len(name), *(len(row[i]) for row in cells)) for i, name in enumerate(columns)]
    # text lines up on the left, numbers on the right
    is_text = [any(isinstance(row[i], str) for row in rows) for i in range(len(columns))]

    def line(values):
        return "  ".join(
            v.ljust(w) if text else v.rjust(w) for v, w, text in zip(values, widths, is_text)
        ).rstrip()

    return "\n".join([line(columns), line(["-" * w for w in widths]), *map(line, cells)])


def format_answer(reply: Reply, result: QueryResult | None) -> str:
    """Build the text to show. result is None when the question was refused."""
    if not reply.answerable:
        return f"I can't answer that from this data.\n{reply.reason}"

    if result.error:
        return f"Something went wrong running the query.\n{result.error}\n\nSQL: {reply.sql}"

    if all(value is None for row in result.rows for value in row):
        return f"No data found.\n\nSQL: {reply.sql}"

    parts = [reply.reason, format_table(result.columns, result.rows)]
    if result.truncated:
        parts.append(f"Only the first {MAX_ROWS} rows are shown.")
    parts.append(f"SQL: {reply.sql}")
    return "\n\n".join(parts)


def main():
    if len(sys.argv) != 2:
        sys.exit('Usage: answer.py "your question"')
    question = sys.argv[1]

    try:
        reply = generate_sql(question)
    except ValidationError:
        sys.exit("The model's reply couldn't be used. Try asking again.")
    except Exception as e:
        sys.exit(f"Couldn't reach the model ({type(e).__name__}). Check your connection and API key.")

    if reply.answerable:
        result = check_sql(reply.sql, question)
    else:
        result = None
        log_query(question, None, QueryResult([], []))

    print(format_answer(reply, result))


if __name__ == "__main__":
    main()
