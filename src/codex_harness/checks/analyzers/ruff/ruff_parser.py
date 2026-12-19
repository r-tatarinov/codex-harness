import json
from pathlib import Path

from .ruff_finding import RuffFinding


class RuffParser:
    def parse(
        self, output: str, returncode: int, path: Path | None
    ) -> list[RuffFinding]:
        try:
            diagnostics = json.loads(output)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Ruff returned invalid JSON") from exc
        if not isinstance(diagnostics, list):
            raise TypeError("Ruff diagnostics must be a JSON array")
        if bool(diagnostics) != (returncode == 1):
            raise RuntimeError("Ruff diagnostics do not match its exit status")
        return [
            self.parse_diagnostic(
                item, path if path is not None else Path(item["filename"])
            )
            for item in diagnostics
        ]

    def parse_diagnostic(self, diagnostic: dict, path: Path) -> RuffFinding:
        try:
            code = diagnostic["code"]
            message = diagnostic["message"]
            row = diagnostic["location"]["row"]
            column = diagnostic["location"]["column"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError("Ruff returned a malformed diagnostic") from exc
        if code is None and diagnostic.get("name") == "invalid-syntax":
            code = "invalid-syntax"
        if not isinstance(code, str) or not isinstance(message, str):
            raise TypeError("Ruff diagnostic code and message must be strings")
        if type(row) is not int or type(column) is not int or row < 1 or (column < 1):
            raise ValueError("Ruff diagnostic location must contain positive integers")
        return RuffFinding(code, message, str(path), row, column)
