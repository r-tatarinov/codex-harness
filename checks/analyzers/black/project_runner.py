import io
import json
import os
import sys
from contextlib import redirect_stderr
from pathlib import Path

import black
from black.files import find_project_root
from click.exceptions import Exit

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
    json.dump(findings, sys.stdout)


def _check(options: list[str], paths: list[str]) -> dict[str, list[int] | None]:
    workers = min(4, os.cpu_count() or 1)
    arguments = ["--check", "--verbose", "--no-cache", f"--workers={workers}", *options]
    with (
        redirect_stderr(io.StringIO()) as log,
        black.main.make_context("black", [*arguments, "--", *paths], obj={}) as context,
    ):
        context.params["diff"] = False
        try:
            black.main.invoke(context)
        except Exit as result:
            return parse_report(result.exit_code, log.getvalue())
    raise RuntimeError("Black did not report its exit status")


if __name__ == "__main__":
    main()
