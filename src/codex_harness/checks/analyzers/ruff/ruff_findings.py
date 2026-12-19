from collections.abc import Iterable

from codex_harness.checks.analyzers.tool_finding import ToolFinding


class RuffFindings:
    def collapse_nesting(self, findings: Iterable[ToolFinding]) -> list[ToolFinding]:
        others: list[ToolFinding] = []
        nesting: dict[tuple[str, str | None], ToolFinding] = {}
        for finding in findings:
            if finding.code != "PLR1702":
                others.append(finding)
                continue
            key = (finding.path, finding.symbol)
            previous = nesting.get(key)
            rank = (finding.metric_value, -finding.line)
            if previous is None or rank > (previous.metric_value, -previous.line):
                nesting[key] = finding
        others.extend(sorted(nesting.values(), key=lambda item: item.line))
        return others
