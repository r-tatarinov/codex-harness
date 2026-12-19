from pathlib import Path

from codex_harness.checks.analyzers.frontend.node_process import NodeProcess
from codex_harness.checks.config import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.projects.project_locator import ProjectLocator
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.checks.projects.project_settings import (
    FRONTEND_ANALYZERS,
    ProjectSettings,
)

from .check import Check


class ProjectInspector:
    PROJECT_LOCATOR = ProjectLocator
    LOADER = ConfigurationLoader
    POLICY = ProjectPolicy

    def __init__(self, process: NodeProcess) -> None:
        self._process = process
        self._locator = self.PROJECT_LOCATOR(HARNESS_ROOT)

    def inspect(self, cwd: Path, quality: QualityConfig) -> list[Check]:
        root = self._locator.find(cwd)
        if root is None:
            return []
        try:
            policy = self.POLICY(root, HARNESS_ROOT)
            project = policy.load()
            if policy.defaults.enabled:
                loader = self.LOADER(CONFIG_PATH)
                quality = loader.load(
                    read_only=True, overrides=policy.python_overrides()
                )
            settings = policy.configure(quality, project)
            checks = [self._check_policy(policy, project)]
            if policy.defaults.enabled:
                checks.append(self._global_checks(policy, project))
                if any(check.status != "PASS" for check in checks):
                    return checks
            checks.extend(
                self._check_tool(tool)
                for tool in settings.enabled_tools
                if tool.name in FRONTEND_ANALYZERS
            )
            return checks
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return [Check("Project", "FAIL", str(exc))]

    def _check_policy(self, policy: ProjectPolicy, project: ProjectSettings) -> Check:
        try:
            policy.verify(project)
        except ValueError as exc:
            return Check("Project policy", "FAIL", str(exc))
        return Check("Project policy", "PASS", str(policy.root))

    def _global_checks(self, policy: ProjectPolicy, project: ProjectSettings) -> Check:
        if policy.defaults.trusted_root(policy.root) is None:
            return Check(
                "Global checks",
                "UNKNOWN",
                "No trusted Codex project entry. Automatic checks will be skipped.",
            )
        if not project.active_analyzers:
            return Check(
                "Global checks", "UNKNOWN", "No selected analyzer matches this stack."
            )
        return Check(
            "Global checks",
            "PASS",
            f"{', '.join(project.languages)} → {', '.join(project.active_analyzers)}",
        )

    def _check_tool(self, tool: ToolConfig) -> Check:
        try:
            self._process.probe(tool)
        except (OSError, RuntimeError, ValueError) as exc:
            return Check(tool.name, "FAIL", str(exc))
        return Check(
            tool.name, "PASS", "Local packages and Node engine requirements checked"
        )
