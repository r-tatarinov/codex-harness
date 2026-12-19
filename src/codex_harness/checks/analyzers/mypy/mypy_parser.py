from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding


class MypyParser:
    def file_findings(self, messages: list[dict], path: str) -> list[ToolFinding]:
        return [self._diagnostic(item, path) for item in messages]

    def project_findings(
        self, messages: list[dict], documents: tuple[SourceDocument, ...]
    ) -> list[ToolFinding]:
        root = documents[0].working_directory
        paths = {document.path for document in documents}
        findings = []
        for item in messages:
            name = item.get("file")
            if not isinstance(name, str) or not name:
                raise RuntimeError("MyPy reported a malformed file")
            path = root / name
            if path not in paths:
                raise RuntimeError("MyPy reported an unrequested file")
            findings.append(self._diagnostic(item, str(path)))
        return findings

    def _diagnostic(self, diagnostic: dict, path: str) -> ToolFinding:
        try:
            message = diagnostic["message"]
            code = diagnostic.get("code") or "mypy"
            line = diagnostic.get("line") or 1
            column = diagnostic.get("column") or 1
        except KeyError as exc:
            raise RuntimeError("MyPy returned malformed JSON output") from exc
        return ToolFinding("mypy", code, message, path, line, column)
