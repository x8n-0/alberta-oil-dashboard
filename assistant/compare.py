import math

def values_match(gold, model) -> bool:
    if isinstance(gold, float) and isinstance(model, (int, float)):
        return math.isclose(gold, model, rel_tol=0.0001, abs_tol=0.01)
    return gold == model


def is_correct(gold_rows: list[tuple], model_rows: list[tuple]) -> bool:
    if not model_rows or len(gold_rows) != len(model_rows):
        return False
    return any(
        all(values_match(gold[0], model[i]) for gold, model in zip(gold_rows, model_rows))
        for i in range(len(model_rows[0]))
    )


def includes_answer(gold_rows: list[tuple], model_rows: list[tuple]) -> bool:
    # for loosely worded questions: the one gold value may sit anywhere in the reply
    answer = gold_rows[0][0]
    return any(values_match(answer, value) for row in model_rows for value in row)
