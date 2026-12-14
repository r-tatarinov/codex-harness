from collections.abc import Iterator
from pathlib import Path

from ..schema import SourceDocument, ToolFinding
from .schema import Flake8Finding

DELIMITER = "\x1f"
OUTPUT_FORMAT = DELIMITER.join(("%(row)d", "%(col)d", "%(code)s", "%(text)s"))


def project_output(
    output: str, returncode: int, documents: tuple[SourceDocument, ...]
) -> dict[str, str]:
    lines = output.splitlines()
    if bool(lines) != (returncode == 1):
        raise RuntimeError("Flake8 diagnostics do not match its exit status")
    paths = {str(document.path) for document in documents}
    results: dict[str, str] = {}
    for line in lines:
        name, separator, diagnostic = line.partition(DELIMITER)
        if not separator or name not in paths:
            raise RuntimeError("Flake8 reported a malformed or unrequested file")
        results[name] = results.get(name, "") + diagnostic + "\n"
    return results


def parse_metric_output(
    output: str, returncode: int, path: Path
) -> list[Flake8Finding]:
    return [
        Flake8Finding(*fields)
        for fields in _diagnostics(output, returncode, path, metric=True)
    ]


def parse_regular_output(output: str, returncode: int, path: Path) -> list[ToolFinding]:
    return [
        ToolFinding("flake8", *fields)
        for fields in _diagnostics(output, returncode, path, metric=False)
    ]


def _diagnostics(
    output: str, returncode: int, path: Path, *, metric: bool
) -> Iterator[tuple[str, str, str, int, int]]:
    lines = output.splitlines()
    for line in lines:
        parts = line.split(DELIMITER, maxsplit=3)
        if len(parts) != 4:
            raise RuntimeError("Flake8 returned a malformed diagnostic")
        row, column, code, message = parts
        if metric and (code != "CFQ001" or not message):
            raise RuntimeError("Flake8 returned an unexpected diagnostic")
        yield (
            code,
            message,
            str(path),
            _positive_integer(row, "row"),
            _positive_integer(column, "column"),
        )
    if bool(lines) != (returncode == 1):
        raise RuntimeError("Flake8 diagnostics do not match its exit status")


def _positive_integer(raw_value: str, name: str) -> int:
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"Flake8 returned an invalid {name}") from exc
    if value < 1:
        raise RuntimeError(f"Flake8 returned an invalid {name}")
    return value
