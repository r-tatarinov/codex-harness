import re

from ..schema import ToolFinding

SYNTAX_REPORTS = (
    re.compile(
        r"error: cannot parse(?: for target version [^:]+)?: "
        r"(?P<path>.+):(?P<line>\d+):(?P<column>\d+)"
    ),
    re.compile(
        r"error: cannot format (?P<path>.+): Cannot parse(?: for target version [^:]+)?: "
        r"(?P<line>\d+):(?P<column>\d+): .*"
    ),
)


def parse_report(status: int, output: str) -> dict[str, list[int] | None]:
    findings = _findings(output)
    expected = 1 if findings else 0
    if any(location is not None for location in findings.values()):
        expected = 123
    if status != expected:
        raise RuntimeError(output.strip() or f"Black failed with status {status}")
    return findings


def to_finding(path: str, location: list[int] | None) -> ToolFinding:
    if location is None:
        return ToolFinding(
            "black", "BLACK_FORMAT", "File would be reformatted", path, 1
        )
    line, column = location
    return ToolFinding(
        "black", "SyntaxError", "Source syntax is invalid", path, line, column
    )


def _findings(output: str) -> dict[str, list[int] | None]:
    findings: dict[str, list[int] | None] = {}
    for line in output.splitlines():
        if line.startswith("would reformat "):
            findings[line.removeprefix("would reformat ")] = None
            continue
        if not line.startswith("error: "):
            continue
        path, location = _syntax_error(line)
        findings[path] = location
    return findings


def _syntax_error(line: str) -> tuple[str, list[int]]:
    for pattern in SYNTAX_REPORTS:
        match = pattern.fullmatch(line)
        if match is not None:
            return match["path"], [int(match["line"]), int(match["column"]) + 1]
    raise RuntimeError(line)
