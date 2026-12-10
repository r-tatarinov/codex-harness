import re

from ..schema import ToolFinding

SONAR_REFERENCES = {
    "sonarjs/no-identical-conditions": (
        (
            r"This condition is covered by the one on line \d+",
            "This condition is covered by another condition",
        ),
        (
            r"This case duplicates the one on line \d+",
            "This case duplicates another case",
        ),
    ),
    "sonarjs/no-identical-functions": (
        (
            r"Update this function so that its implementation is not identical to the one on line \d+\.",
            "Update this function so that its implementation is not identical to another function.",
        ),
    ),
    "sonarjs/no-duplicated-branches": (
        (
            r"Merge this (branch|case) with the identical one on line \d+, or update it if it should differ\.",
            r"Merge this \1 with the identical branch, or update it if it should differ.",
        ),
    ),
}


def normalize_message(code: str, message: str) -> str:
    for pattern, replacement in SONAR_REFERENCES.get(code, ()):
        if re.fullmatch(pattern, message):
            return re.sub(pattern, replacement, message)
    return message


def findings(raw: list[dict]) -> list[ToolFinding]:
    ordinary = []
    metrics: dict[tuple, ToolFinding] = {}
    for item in raw:
        finding = ToolFinding(**item)
        if finding.comparison == "metric":
            previous = metrics.get(finding.metric_key)
            if previous is None or (finding.value or 0) > (previous.value or 0):
                metrics[finding.metric_key] = finding
        else:
            ordinary.append(
                ToolFinding(
                    finding.tool,
                    finding.code,
                    normalize_message(finding.code, finding.message),
                    finding.path,
                    finding.line,
                    finding.column,
                )
            )
    return [*ordinary, *metrics.values()]
