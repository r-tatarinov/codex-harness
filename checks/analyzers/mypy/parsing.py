import json

from ..schema import SourceDocument, ToolFinding


def parse_output(output: str, fallback_path: str) -> list[ToolFinding]:
    return [_diagnostic(item, fallback_path) for item in _messages(output)]


def syntax_errors(output: str) -> bool:
    messages = _messages(output)
    return bool(messages) and all(item.get("code") == "syntax" for item in messages)


def project_findings(
    output: str, documents: tuple[SourceDocument, ...]
) -> list[ToolFinding]:
    root = documents[0].working_directory
    paths = {document.path for document in documents}
    findings = []
    for item in _messages(output):
        name = item.get("file")
        if not isinstance(name, str) or not name:
            raise RuntimeError("MyPy reported a malformed file")
        path = root / name
        if path not in paths:
            raise RuntimeError("MyPy reported an unrequested file")
        findings.append(_diagnostic(item, str(path)))
    return findings


def _messages(output: str) -> list[dict]:
    try:
        items = [json.loads(line) for line in output.splitlines() if line.strip()]
    except json.JSONDecodeError as exc:
        raise RuntimeError("MyPy returned malformed JSON output") from exc
    if any(not isinstance(item, dict) for item in items):
        raise RuntimeError("MyPy returned malformed JSON output")
    return items


def _diagnostic(diagnostic: dict, path: str) -> ToolFinding:
    try:
        message = diagnostic["message"]
        code = diagnostic.get("code") or "mypy"
        line = diagnostic.get("line") or 1
        column = diagnostic.get("column") or 1
    except KeyError as exc:
        raise RuntimeError("MyPy returned malformed JSON output") from exc
    return ToolFinding("mypy", code, message, path, line, column)
