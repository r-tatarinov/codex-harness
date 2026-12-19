import re
from dataclasses import dataclass

from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.symbol_index import SymbolIndex

MEASUREMENT_RE = re.compile("\\((\\d+) > (\\d+)\\)$")


@dataclass(frozen=True)
class RuffFinding:
    code: str
    message: str
    path: str
    line: int
    column: int

    def metric(self, limits: dict[str, int], symbols: SymbolIndex) -> ToolFinding:
        symbol = symbols.lookup(self.line, enclosing=self.code == "PLR1702")
        if symbol is None:
            raise RuntimeError(f"Cannot locate function for Ruff metric: {self}")
        if self.code not in limits:
            raise RuntimeError(f"Unexpected Ruff metric diagnostic: {self.code}")
        measurement = MEASUREMENT_RE.search(self.message)
        if measurement is None:
            raise RuntimeError(f"Unrecognized Ruff metric message: {self.message}")
        value, limit = map(int, measurement.groups())
        if limit != limits[self.code] or value <= limit:
            raise RuntimeError(f"Invalid Ruff metric measurement: {self.message}")
        return ToolFinding(
            tool="ruff",
            comparison="metric",
            limit=limit,
            code=self.code,
            path=self.path,
            symbol=symbol,
            line=self.line,
            value=value,
            message=self.message,
        )

    def ordinary(self) -> ToolFinding:
        return ToolFinding(
            tool="ruff",
            code=self.code,
            message=self.message,
            path=self.path,
            line=self.line,
            column=self.column,
        )
