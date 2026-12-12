import json

from ..schema import ToolFinding


def parse_output(output: str, fallback_path: str) -> list[ToolFinding]:
    return [
        _diagnostic(line, fallback_path) for line in output.splitlines() if line.strip()
    ]


def _diagnostic(raw_line: str, path: str) -> ToolFinding:
    try:
        diagnostic = json.loads(raw_line)
        message = diagnostic["message"]
        code = diagnostic.get("code") or "mypy"
        line = diagnostic.get("line") or 1
        column = diagnostic.get("column") or 1
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise RuntimeError("MyPy returned malformed JSON output") from exc
    return ToolFinding("mypy", code, message, path, line, column)
