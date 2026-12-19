import re
from dataclasses import dataclass

from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.symbol_index import SymbolIndex

MEASUREMENT_RE = re.compile(
    "^Function (?P<name>\\S+) has length (?P<value>\\d+) that exceeds max allowed length (?P<limit>\\d+)$"
)


@dataclass(frozen=True)
class Flake8Finding:
    code: str
    message: str
    path: str
    line: int
    column: int

    def metric(self, max_lines: int, symbols: SymbolIndex) -> ToolFinding:
        symbol = symbols.lookup(self.line)
        if symbol is None:
            raise RuntimeError(f"Cannot locate function for CFQ001: {self}")
        measurement = MEASUREMENT_RE.fullmatch(self.message)
        if measurement is None:
            raise RuntimeError(f"Unrecognized CFQ001 message: {self.message}")
        value = int(measurement.group("value"))
        reported_limit = int(measurement.group("limit"))
        if measurement.group("name") != symbol.rsplit(".", maxsplit=1)[-1]:
            raise RuntimeError(f"CFQ001 function name does not match {symbol}")
        if reported_limit != max_lines or value <= max_lines:
            raise RuntimeError(f"Invalid CFQ001 measurement: {self.message}")
        return ToolFinding(
            tool="flake8",
            comparison="metric",
            limit=max_lines,
            code="CFQ001",
            path=self.path,
            symbol=symbol,
            line=self.line,
            column=self.column,
            value=value,
            message=self.message,
        )
