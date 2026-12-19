import json

from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.configuration_error import ConfigurationError


class PylintParser:
    def parse_output(self, output: str, path: str) -> list[ToolFinding]:
        return [self._diagnostic(item, path) for item in self._messages(output)]

    def project_findings(self, output: str, paths: set[str]) -> list[ToolFinding]:
        findings = []
        for item in self._messages(output):
            path = item.get("absolutePath")
            if not isinstance(path, str) or path not in paths:
                raise RuntimeError("Pylint reported a malformed or unrequested file")
            findings.append(self._diagnostic(item, path))
        return findings

    def _messages(self, output: str) -> list[dict]:
        try:
            diagnostics = json.loads(output)["messages"]
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise RuntimeError("Pylint returned invalid JSON2 output") from exc
        if not isinstance(diagnostics, list):
            raise TypeError("Pylint diagnostics must be an array")
        for item in diagnostics:
            if not isinstance(item, dict):
                raise TypeError("Pylint returned a malformed diagnostic")
            if item.get("type") == "fatal":
                raise RuntimeError(f"Pylint failed: {item.get('message')}")
            if (
                item.get("messageId") == "W0012"
                and item.get("module") == "Command line"
            ):
                raise ConfigurationError(f"tools.pylint.rules: {item.get('message')}")
        return diagnostics

    def _diagnostic(self, diagnostic: dict, path: str) -> ToolFinding:
        try:
            code = diagnostic["messageId"]
            message = diagnostic["message"]
            line = diagnostic["line"]
            column = diagnostic["column"] + 1
        except (KeyError, TypeError) as exc:
            raise RuntimeError("Pylint returned a malformed diagnostic") from exc
        return ToolFinding("pylint", code, message, path, line, column)
