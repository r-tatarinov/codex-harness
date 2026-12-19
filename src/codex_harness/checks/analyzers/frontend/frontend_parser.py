import re
from dataclasses import replace
from typing import ClassVar

from codex_harness.checks.analyzers.tool_finding import ToolFinding


class FrontendParser:
    SONAR_REFERENCES: ClassVar[dict[str, tuple[tuple[str, str], ...]]] = {
        "sonarjs/no-identical-conditions": (
            (
                "This condition is covered by the one on line \\d+",
                "This condition is covered by another condition",
            ),
            (
                "This case duplicates the one on line \\d+",
                "This case duplicates another case",
            ),
        ),
        "sonarjs/no-identical-functions": (
            (
                "Update this function so that its implementation is not identical to the one on line \\d+\\.",
                "Update this function so that its implementation is not identical to another function.",
            ),
        ),
        "sonarjs/no-duplicated-branches": (
            (
                "Merge this (branch|case) with the identical one on line \\d+, or update it if it should differ\\.",
                "Merge this \\1 with the identical branch, or update it if it should differ.",
            ),
        ),
    }

    def findings(self, raw: list[dict]) -> list[ToolFinding]:
        ordinary = []
        metrics: dict[tuple[str, str, str, str | None], ToolFinding] = {}
        for item in raw:
            finding = ToolFinding(**item)
            if finding.comparison == "occurrence":
                message = self.normalize_message(finding.code, finding.message)
                if message != finding.message:
                    finding = replace(finding, message=message)
                ordinary.append(finding)
                continue
            previous = metrics.get(finding.metric_key)
            if previous is None or finding.metric_value > previous.metric_value:
                metrics[finding.metric_key] = finding
        return [*ordinary, *metrics.values()]

    def normalize_message(self, code: str, message: str) -> str:
        for pattern, replacement in self.SONAR_REFERENCES.get(code, ()):
            if match := re.fullmatch(pattern, message):
                return match.expand(replacement)
        return message
