"""Evaluator-only independent synthetic estimate oracle; never ship to solver."""
import argparse
import hashlib
import json
from pathlib import Path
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
    known_total = sum((v for v in expected.values() if v is not None), Decimal(0))
    valid_total = ("total" in answer and answer["total"] is None if missing else
                   equal_money(answer.get("total"), known_total))
    if not valid_total:
        errors.append("total")
    return errors


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key: {key}")
        out[key] = value
    return out


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("answer", type=Path)
    args = parser.parse_args()
    try:
        raw_case = args.case.read_bytes()
        raw_answer = args.answer.read_bytes()
        options = {"object_pairs_hook": unique_object, "parse_constant": reject_constant}
        case = json.loads(raw_case, **options)
        answer = json.loads(raw_answer, **options)
        errors = assess(case, answer)
        report = {"accepted": not errors, "errors": errors,
                  "case_sha256": hashlib.sha256(raw_case).hexdigest(),
                  "answer_sha256": hashlib.sha256(raw_answer).hexdigest()}
        code = int(bool(errors))
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation) as exc:
        report = {"accepted": False, "errors": ["invalid_input"], "detail": str(exc)}
        code = 2
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
