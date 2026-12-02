"""Synthetic retry configuration audit; limits below are application policy."""
import json
import math
import re
import sys
from datetime import timedelta

import temporalio.api.common.v1
import temporalio.common

FIELDS = ("initial_seconds", "maximum_seconds", "backoff_coefficient",
          "maximum_attempts", "non_retryable_error_types")


def audit(data):
    if type(data) is not dict or set(data) - set(FIELDS):
        raise ValueError("app policy: expected object with only known keys")
    if not {FIELDS[0], FIELDS[2], FIELDS[3]} <= set(data):
        raise ValueError("app policy: missing required fields")
    initial = data["initial_seconds"]
    maximum = data.get("maximum_seconds", initial * 100 if type(initial) is int else None)
    attempts = data["maximum_attempts"]
    coefficient = data["backoff_coefficient"]
    names = data.get("non_retryable_error_types", [])
    for value, limit in ((initial, 3600), (maximum, 3600), (attempts, 20)):
        if type(value) is not int or not 1 <= value <= limit:
            raise ValueError("app policy: integer interval 1..3600 or attempts 1..20 required")
    if maximum < initial:
        raise ValueError("app policy: maximum must be at least initial")
    if type(coefficient) not in (int, float) or not 1 <= coefficient <= 10 or not math.isfinite(coefficient):
        raise ValueError("app policy: finite coefficient 1..10 required")
    if type(names) is not list or len(names) > 10:
        raise ValueError("app policy: at most 10 unique error names")
    if any(type(n) is not str or re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", n, re.ASCII) is None for n in names):
        raise ValueError("app policy: invalid ASCII error name")
    if len(set(names)) != len(names):
        raise ValueError("app policy: duplicate error names")
    policy = temporalio.common.RetryPolicy(
        initial_interval=timedelta(seconds=initial),
        maximum_interval=timedelta(seconds=maximum) if "maximum_seconds" in data else None,
        backoff_coefficient=float(coefficient), maximum_attempts=attempts,
        non_retryable_error_types=names,
    )
    proto = temporalio.api.common.v1.RetryPolicy()
    policy.apply_to_proto(proto)
    restored = temporalio.common.RetryPolicy.from_proto(proto)
    return dict(zip(FIELDS, (int(restored.initial_interval.total_seconds()),
                            int(restored.maximum_interval.total_seconds()),
                            restored.backoff_coefficient, restored.maximum_attempts,
                            list(restored.non_retryable_error_types or []))))


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("app policy: duplicate JSON key")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(4097)
        if len(raw) > 4096:
            raise ValueError("app policy: input exceeds 4096 bytes")
        data = json.loads(raw, object_pairs_hook=reject_duplicates)
        report = audit(data)
    except (ValueError, UnicodeError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
