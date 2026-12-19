import json
import tomllib
from importlib.resources import files

from codex_harness.checks.analyzers.ruff.ruff_options import METRIC_SETTINGS
from codex_harness.checks.config.configuration_writer import ConfigurationWriter
from codex_harness.checks.config.defaults import DEFAULT_CONFIG
from codex_harness.checks.projects.project_settings import (
    METRIC_LIMITS,
    ProjectSettings,
)
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.python_config import PythonConfig

from .frontend_rules import FrontendRules
from .quality_profile import QualityProfile


class RuleCatalog:
    CONFIGURATION_WRITER = ConfigurationWriter
    FRONTEND = FrontendRules

    def __init__(self) -> None:
        self.writer = self.CONFIGURATION_WRITER()
        directory = files("codex_harness.quality")
        self.groups = {
            key: self.FRONTEND.active_rules(
                json.loads(directory.joinpath(f"{key}-rules.json").read_text("utf-8"))
            )
            for key in ("strict", "recommended")
        }
        self.groups["custom"] = self.groups["strict"]
        self.descriptions = {key: value[1] for key, value in METRIC_SETTINGS.items()}
        self.descriptions["CFQ001"] = "max-function-length"
        self.defaults = PythonConfig.model_validate(
            tomllib.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
        )

    def profiles(self) -> list[QualityProfile]:
        return [
            QualityProfile(
                id=name,
                default=name == ProjectSettings.profile,
                rules={key: len(value) for key, value in groups.items()},
                limits=self.FRONTEND.thresholds(groups["javascript"]),
            )
            for name, groups in self.groups.items()
        ]

    def validate(
        self, project: ProjectContext, settings: ProjectSettings, *, global_scope: bool
    ) -> None:
        groups = self.groups[settings.profile]
        saved = (
            project.policy.load().rules
            if settings.rules and project.configured and (not global_scope)
            else {}
        )
        for key, value in settings.rules.items():
            if key in saved and saved[key] == value:
                continue
            if key == "vue/comment-directive" or not any(
                key in group for group in groups.values()
            ):
                raise ValueError(f"Unknown or protected ESLint rule: {key}")
            if key in METRIC_LIMITS or key == "@typescript-eslint/max-params":
                raise ValueError(f"Edit {key} using its numeric limit")
            self.FRONTEND.severity(value)
            self.writer.encode(value)
