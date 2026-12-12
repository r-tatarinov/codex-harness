from ..checks.analyzers.schema import ToolFinding
from .schema import AttemptState


def build_reason(regressions: list[ToolFinding]) -> str:
    lines = ["Code quality regression detected."]
    grouped: dict[str, list[ToolFinding]] = {}
    for finding in regressions:
        grouped.setdefault(finding.tool, []).append(finding)
    for tool, findings in grouped.items():
        lines.extend(("", f"{tool}:"))
        lines.extend(finding_line(finding) for finding in findings)
    return "\n".join(lines)


def finding_line(finding: ToolFinding) -> str:
    location = f"{finding.path}:{finding.line}:{finding.column}"
    line = f"- {location}: {finding.code} {finding.message}"
    if finding.comparison == "metric":
        return f"{line} [{finding.symbol}: {finding.value} > {finding.limit}]"
    return line


def failure_reason(state: AttemptState, maximum: int) -> str:
    count = min(state.consecutive_failed_attempts, maximum)
    lines = ["Verification failed.", f"Verification attempt {count}/{maximum}"]
    if count >= maximum:
        lines.append("Retry limit reached for the current turn.")
    lines.extend(("", "Last diagnostics:", state.last_failure or ""))
    return "\n".join(lines)
