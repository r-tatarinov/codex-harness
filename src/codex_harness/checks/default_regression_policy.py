from collections import Counter
from collections.abc import Sequence

from codex_harness.checks.analyzers.tool_finding import ToolFinding


class DefaultRegressionPolicy:
    def compare(
        self, before: Sequence[ToolFinding], after: Sequence[ToolFinding]
    ) -> list[ToolFinding]:
        occurrences = Counter(
            finding.occurrence_key
            for finding in before
            if finding.comparison == "occurrence"
        )
        metrics = {
            finding.metric_key: finding.metric_value
            for finding in before
            if finding.comparison == "metric"
        }
        regressions: list[ToolFinding] = []
        for finding in after:
            if finding.comparison == "metric":
                previous = metrics.get(finding.metric_key)
                if previous is not None and finding.metric_value <= previous:
                    continue
            elif occurrences[finding.occurrence_key] > 0:
                occurrences[finding.occurrence_key] -= 1
                continue
            regressions.append(finding)
        return regressions
