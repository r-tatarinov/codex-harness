import json
import re
from dataclasses import replace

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


def parse_output(name: str, output: str) -> list[dict]:
    raw = json.loads(output)
    if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
        raise ValueError(f"Invalid {name} output")
    return raw


def findings(raw: list[dict]) -> list[ToolFinding]:
    ordinary = []
    metrics: dict[tuple[str, str, str, str | None], ToolFinding] = {}
    for item in raw:
        finding = ToolFinding(**item)
        if finding.comparison == "occurrence":
            message = normalize_message(finding.code, finding.message)
            if message != finding.message:
                finding = replace(finding, message=message)
            ordinary.append(finding)
            continue
        previous = metrics.get(finding.metric_key)
        if previous is None or finding.metric_value > previous.metric_value:
            metrics[finding.metric_key] = finding
    return [*ordinary, *metrics.values()]


def normalize_message(code: str, message: str) -> str:
    for pattern, replacement in SONAR_REFERENCES.get(code, ()):
        if match := re.fullmatch(pattern, message):
            return match.expand(replacement)
    return message
