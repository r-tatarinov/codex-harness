from collections.abc import Sequence
from typing import Protocol

from codex_harness.checks.analyzers.tool_finding import ToolFinding


class RegressionPolicy(Protocol):
    def compare(
        self, before: Sequence[ToolFinding], after: Sequence[ToolFinding]
    ) -> list[ToolFinding]: ...
