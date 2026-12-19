from dataclasses import dataclass, replace

from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.projects.project_settings import ProjectSettings


@dataclass(frozen=True)
class QualityConfig:
    max_attempts: int
    tools: dict[str, ToolConfig]
    project: ProjectSettings | None = None
    policy_identity: str = ""

    @property
    def enabled_tools(self) -> tuple[ToolConfig, ...]:
        return tuple(tool for tool in self.tools.values() if tool.enabled)

    def for_project(self) -> "QualityConfig":
        if self.project is None:
            return self
        tools = {}
        for name, tool in self.tools.items():
            options = tool.options
            if "stage" in options:
                options = {**options, "stage": "project"}
            tools[name] = replace(
                tool, timeout_seconds=self.project.project_timeout, options=options
            )
        return replace(self, tools=tools)
