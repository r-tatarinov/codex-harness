from ..checks.analyzers.schema import ToolFinding


class RegressionReport:
    FORMATTING_CODES = frozenset({"BLACK_FORMAT", "PRETTIER_FORMAT"})

    def render(self, regressions: list[ToolFinding], warnings: list[str]) -> str:
        lines = ["Code quality regression detected."]
        grouped: dict[str, list[ToolFinding]] = {}
        for finding in regressions:
            grouped.setdefault(finding.tool, []).append(finding)
        for tool, findings in grouped.items():
            lines.extend(("", f"{tool}:"))
            lines.extend(finding.display() for finding in findings)
        lines.extend(warnings)
        if any(finding.code in self.FORMATTING_CODES for finding in regressions):
            lines.extend(
                (
                    "",
                    "Correct formatting with the enabled Harness tools:",
                    "codex-harness format --cwd <project-root> --write -- <files listed above>",
                    "This command uses the selected Harness formatters and project configuration. Syntax errors require a code or data correction.",
                )
            )
        return "\n".join(lines)
