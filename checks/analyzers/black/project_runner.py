import io
import json
import os
import sys
from contextlib import redirect_stderr
from pathlib import Path

import black
from black.files import find_project_root

from .parsing import parse_report


def main() -> None:
    options, paths = json.load(sys.stdin)
    os.environ.pop("GITHUB_OUTPUT", None)
    groups: dict[Path | None, list[str]] = {}
    for path in paths:
        root, _ = find_project_root((os.path.dirname(path),))
        groups.setdefault(root, []).append(path)
    findings = {}
    for files in groups.values():
        findings.update(_check(options, files))
    sys.stdout.write("\n")
    json.dump(findings, sys.stdout)


def _check(options: list[str], paths: list[str]) -> dict[str, list[int] | None]:
    workers = min(4, os.cpu_count() or 1)
    arguments = ["--check", "--verbose", "--no-cache", f"--workers={workers}", *options]
    with redirect_stderr(io.StringIO()) as log:
        status = black.main.main(
            args=[*arguments, "--", *paths],
            prog_name="black",
            standalone_mode=False,
            obj={},
        )
    return parse_report(status, log.getvalue())


if __name__ == "__main__":
    main()
