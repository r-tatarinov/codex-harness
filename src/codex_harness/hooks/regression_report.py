from codex_harness.checks.analyzers.tool_finding import ToolFinding


class RegressionReport:
    FORMATTING_CODES = frozenset({"BLACK_FORMAT", "PRETTIER_FORMAT"})

    def render(self, regressions: list[ToolFinding], warnings: list[str]) -> str:
        lines = ["Code quality regression detected."]
        grouped: dict[str, list[ToolFinding]] = {}
        for finding in regressions:
            grouped.setdefault(finding.tool, []).append(finding)
        for tool, findings in grouped.items():
            lines.extend(("", f"{tool}:"))
            lines.extend(self._diagnostics(findings))
        lines.extend(warnings)
        if any(finding.code in self.FORMATTING_CODES for finding in regressions):
            lines.extend(
                (
                    "",
                    "Format only files with BLACK_FORMAT or PRETTIER_FORMAT:",
                    "codex-harness format --cwd <project-root> --write -- <files>",
                )
            )
        return "\n".join(lines)

    def _diagnostics(self, findings: list[ToolFinding]) -> list[str]:
        groups: dict[tuple, list[ToolFinding]] = {}
        for item in findings:
            key = item.occurrence_key if item.comparison == "occurrence" else (item,)
            groups.setdefault(key, []).append(item)
        messages = []
        for group in groups.values():
            positions = ", ".join(f"{item.line}:{item.column}" for item in group)
            messages.append(group[0].display(positions))
        return messages
