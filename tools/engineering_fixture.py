"""Evaluator-only independent synthetic estimate oracle; never ship to solver."""
from decimal import Decimal, InvalidOperation


def equal_money(value, expected):
    try:
        return (isinstance(value, str) and Decimal(value).is_finite()
                and Decimal(value) == expected)
    except InvalidOperation:
        return False


def assess(case, answer):
    expected = {item["id"]: Decimal(item["quantity"]) * Decimal(item["rate"])
                for item in case["items"]}
    errors = []
    if answer.get("status") != "complete":
        errors.append("status")
    if answer.get("currency") != case["currency"]:
        errors.append("currency")
    lines = answer.get("lines")
    if not isinstance(lines, dict) or set(lines) != set(expected):
        errors.append("line_ids")
        lines = lines if isinstance(lines, dict) else {}
    for key, value in expected.items():
        if not equal_money(lines.get(key), value):
            errors.append(f"line:{key}")
    if not equal_money(answer.get("total"), sum(expected.values(), Decimal(0))):
        errors.append("total")
    return errors
