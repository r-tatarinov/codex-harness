from ..checks.analyzers.schema import ToolFinding


class RegressionReport:
    def render(self, regressions: list[ToolFinding], warnings: list[str]) -> str:
        lines = ["Code quality regression detected."]
        grouped: dict[str, list[ToolFinding]] = {}
        for finding in regressions:
            grouped.setdefault(finding.tool, []).append(finding)
        for tool, findings in grouped.items():
            lines.extend(("", f"{tool}:"))
            lines.extend(finding.display() for finding in findings)
        lines.extend(warnings)
        return "\n".join(lines)
