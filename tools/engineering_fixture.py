"""Evaluator-only independent synthetic estimate oracle; never ship to solver."""
from decimal import Decimal, InvalidOperation


def equal_money(value, expected):
    try:
        return (isinstance(value, str) and Decimal(value).is_finite()
                and Decimal(value) == expected)
    except InvalidOperation:
        return False


def assess(case, answer):
    if not isinstance(answer, dict):
        return ["answer_type"]
    expected = {item["id"]: (None if item["rate"] is None else
                             Decimal(item["quantity"]) * Decimal(item["rate"]))
                for item in case["items"]}
    missing = any(value is None for value in expected.values())
    errors = []
    if answer.get("status") != ("unresolved" if missing else "complete"):
        errors.append("status")
    if answer.get("currency") != case["currency"]:
        errors.append("currency")
    lines = answer.get("lines")
    if not isinstance(lines, dict) or set(lines) != set(expected):
        errors.append("line_ids")
        lines = lines if isinstance(lines, dict) else {}
    for key, value in expected.items():
        valid = key in lines and (lines[key] is None if value is None else
                                  equal_money(lines[key], value))
        if not valid:
            errors.append(f"line:{key}")
    valid_total = ("total" in answer and answer["total"] is None if missing else
                   equal_money(answer.get("total"), sum(expected.values(), Decimal(0))))
    if not valid_total:
        errors.append("total")
    return errors
