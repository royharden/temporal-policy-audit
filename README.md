# Temporal retry-policy audit

Validate synthetic retry settings and see how the Temporal Python SDK serializes
them. The command reads one JSON object from standard input and prints a normalized
JSON object after a protobuf round trip. It requires no Temporal server.

## Run locally

Create a virtual environment with Python 3.10 or later, activate it, and install
the pinned dependencies with `python -m pip install -r requirements.txt`.
Run the checks in an offline environment once dependencies are available.

```text
python policy_audit.py
{"initial_seconds":2,"maximum_seconds":10,"backoff_coefficient":2,"maximum_attempts":3,"non_retryable_error_types":["Transient"]}
```

Enter the object and send end-of-file, or redirect standard input from a JSON file.
Invalid input produces a diagnostic on standard error and exits with status 2.

The application requires integer intervals of 1–3600 seconds, 1–20 attempts,
a finite coefficient of 1–10, and up to ten unique ASCII error names. Initial
interval, coefficient and attempts are required. Maximum interval and error names
are optional. Without a maximum, the SDK uses 100 times the initial interval,
which must still fit the application limit. Unknown keys, duplicate keys and
inputs larger than 4096 bytes are rejected. These restrictions are study policy.

Run `python -m unittest -v test_policy_audit` to check synthetic acceptance,
rejection, round-trip behavior and deterministic CLI output.

## SDK provenance

This independent Open Source Impact study by Roy Harden uses the published
`temporalio==1.35.0` package. The study reference is
[temporalio/sdk-python at b625314857b608d57aa3e1e6809c9baed086d1b4](https://github.com/temporalio/sdk-python/commit/b625314857b608d57aa3e1e6809c9baed086d1b4).
Temporal Technologies distributes the SDK under the
[MIT license](https://github.com/temporalio/sdk-python/blob/b625314857b608d57aa3e1e6809c9baed086d1b4/LICENSE).
Install dependencies separately using their distribution packages and licenses.

With Git on PATH and a local checkout at the reference commit, run
`python offline_check.py <sdk-checkout>` to compare the installed SDK's Python
files with the pinned Git objects. This optional check compares Python source
and leaves native package artifacts outside its scope. The script does not
install isolation. Use an offline execution environment for the CLI and tests.
