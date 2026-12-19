from typing import Protocol

from codex_harness.checks.config.tool_config import ToolConfig


class AnalyzerConfigurationPolicy(Protocol):
    def validate(self, config: ToolConfig) -> None: ...
