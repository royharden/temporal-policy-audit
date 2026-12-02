import json
import io
import types
import unittest
from unittest.mock import patch

from policy_audit import audit, main

BASE = dict(initial_seconds=2, maximum_seconds=10, backoff_coefficient=2,
            maximum_attempts=3, non_retryable_error_types=["Transient"])


class PolicyTests(unittest.TestCase):
    def test_roundtrip_and_fresh_proto(self):
        expected = dict(BASE, backoff_coefficient=2.0)
        for _ in range(3):
            self.assertEqual(audit(BASE), expected)
        self.assertEqual(list(audit(BASE)), list(BASE))
        self.assertEqual(json.dumps(audit(BASE)), json.dumps(audit(BASE)))

    def test_effective_maximum(self):
        data = {k: v for k, v in BASE.items() if k != "maximum_seconds"}
        self.assertEqual(audit(data)["maximum_seconds"], 200)
        self.assertEqual(audit(dict(data, initial_seconds=36))["maximum_seconds"], 3600)
        with self.assertRaises(ValueError):
            audit(dict(data, initial_seconds=37))
        self.assertEqual(audit(dict(BASE, initial_seconds=37, maximum_seconds=3600))["maximum_seconds"], 3600)

    def test_application_rejections_before_sdk(self):
        cases = [dict(maximum_attempts=x) for x in (0, -1, 21, True, 1.5)]
        cases += [dict(initial_seconds=x) for x in (-1, 0, 3601, True, 1.5, "2", None)]
        cases += [dict(maximum_seconds=x) for x in (-1, 0, 1, 3601, True, None)]
        cases += [dict(backoff_coefficient=x) for x in (0.9, 11, float("nan"), float("inf"), True, "2")]
        cases += [dict(non_retryable_error_types=x) for x in (
            ["A", "A"], ["A" * 33], ["é"], ["1bad"], [True], "A", None,
            ["E" + str(i) for i in range(11)])]
        cases += [dict(extra=1)]
        # Attempts=1 bypasses SDK validation; this must still fail in the app.
        cases += [dict(maximum_seconds=1, maximum_attempts=1)]
        for change in cases:
            with self.subTest(change=change), patch("temporalio.common.RetryPolicy") as sdk:
                with self.assertRaises(ValueError):
                    audit(dict(BASE, **change))
                sdk.assert_not_called()
        for data in ([], {}, {k: v for k, v in BASE.items() if k != "initial_seconds"}):
            with self.assertRaises(ValueError):
                audit(data)

    def test_valid_boundaries(self):
        for attempts in (1, 20):
            self.assertEqual(audit(dict(BASE, maximum_attempts=attempts))["maximum_attempts"], attempts)
        self.assertEqual(audit(dict(BASE, non_retryable_error_types=[]))["non_retryable_error_types"], [])
        names = ["E" + str(i) for i in range(9)] + ["A" * 32]
        self.assertEqual(audit(dict(BASE, non_retryable_error_types=names))["non_retryable_error_types"], names)
        for coefficient in (1, 10):
            self.assertEqual(audit(dict(BASE, initial_seconds=1, maximum_seconds=1,
                                       backoff_coefficient=coefficient))["backoff_coefficient"], coefficient)

    def test_cli_atomic_and_deterministic(self):
        def invoke(raw):
            out, err = io.StringIO(), io.StringIO()
            with patch("sys.stdin", types.SimpleNamespace(buffer=io.BytesIO(raw))), patch("sys.stdout", out), patch("sys.stderr", err):
                code = main()
            return code, out.getvalue(), err.getvalue()
        valid = json.dumps(BASE).encode()
        self.assertEqual(invoke(valid), invoke(valid))
        code, out, err = invoke(valid)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), BASE)
        self.assertEqual(out, '{"initial_seconds":2,"maximum_seconds":10,"backoff_coefficient":2.0,"maximum_attempts":3,"non_retryable_error_types":["Transient"]}\n')
        for raw in (b"x" * 4097, b'{"initial_seconds":2,"initial_seconds":3}', b"{", b"[]",
                    json.dumps(dict(BASE, backoff_coefficient=float("nan"))).encode(),
                    json.dumps(dict(BASE, initial_seconds=37)).replace('"maximum_seconds": 10, ', '').encode()):
            code, out, err = invoke(raw)
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
