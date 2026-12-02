"""Verify an installed Temporal SDK's Python files against the study reference."""
import argparse
from importlib.metadata import distribution
from pathlib import Path
import subprocess

PIN = "b625314857b608d57aa3e1e6809c9baed086d1b4"
ORIGIN = "https://github.com/temporalio/sdk-python.git"
VERSION = "1.35.0"


def git(reference, *args):
    return subprocess.check_output(
        ["git", "-c", "protocol.allow=never", "-C", str(reference), *args]
    )


def verify(reference):
    if git(reference, "rev-parse", "HEAD").decode().strip() != PIN:
        raise ValueError("reference HEAD differs from the study pin")
    if git(reference, "remote", "get-url", "origin").decode().strip() != ORIGIN:
        raise ValueError("reference origin differs from the study upstream")

    sdk = distribution("temporalio")
    if sdk.version != VERSION:
        raise ValueError("installed Temporal SDK version differs from the study release")
    package = Path(sdk.locate_file("temporalio")).resolve()
    paths = sorted(package.rglob("*.py"))
    if not paths:
        raise ValueError("installed SDK has no Python files")
    for path in paths:
        relative = path.relative_to(package).as_posix()
        expected = git(reference, "show", f"{PIN}:temporalio/{relative}")
        if path.read_bytes().replace(b"\r\n", b"\n") != expected.replace(b"\r\n", b"\n"):
            raise ValueError(f"installed Python source differs at temporalio/{relative}")
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="local SDK reference checkout")
    args = parser.parse_args()
    try:
        count = verify(args.reference)
    except (OSError, ValueError, LookupError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Source verification failed: {exc}\n")
    print(f"{count} installed Python files match the pinned reference.")


if __name__ == "__main__":
    main()
