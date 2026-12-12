import re
from collections.abc import Iterable

from ...symbol_index import SymbolIndex
from ..schema import ToolFinding
from .schema import RuffFinding

MEASUREMENT_RE = re.compile(r"\((\d+) > (\d+)\)$")


def to_finding(
    diagnostic: RuffFinding,
    limits: dict[str, int],
    symbols: SymbolIndex,
) -> ToolFinding:
    symbol = symbols.lookup(diagnostic.line, enclosing=diagnostic.code == "PLR1702")
    if symbol is None:
        raise RuntimeError(f"Cannot locate function for Ruff metric: {diagnostic}")
    if diagnostic.code not in limits:
        raise RuntimeError(f"Unexpected Ruff metric diagnostic: {diagnostic.code}")
    measurement = MEASUREMENT_RE.search(diagnostic.message)
    if measurement is None:
        raise RuntimeError(f"Unrecognized Ruff metric message: {diagnostic.message}")
    value, limit = map(int, measurement.groups())
    if limit != limits[diagnostic.code] or value <= limit:
        raise RuntimeError(f"Invalid Ruff metric measurement: {diagnostic.message}")
    return ToolFinding(
        tool="ruff",
        comparison="metric",
        limit=limit,
        code=diagnostic.code,
        path=diagnostic.path,
        symbol=symbol,
        line=diagnostic.line,
        value=value,
        message=diagnostic.message,
    )


def collapse_nesting(findings: Iterable[ToolFinding]) -> list[ToolFinding]:
    others: list[ToolFinding] = []
    nesting: dict[tuple[str, str | None], ToolFinding] = {}
    for finding in findings:
        if finding.code != "PLR1702":
            others.append(finding)
            continue
        key = finding.path, finding.symbol
        previous = nesting.get(key)
        rank = finding.metric_value, -finding.line
        if previous is None or rank > (previous.metric_value, -previous.line):
            nesting[key] = finding
    others.extend(sorted(nesting.values(), key=lambda item: item.line))
    return others


def ordinary_finding(item: RuffFinding) -> ToolFinding:
    return ToolFinding(
        tool="ruff",
        code=item.code,
        message=item.message,
        path=item.path,
        line=item.line,
        column=item.column,
    )
