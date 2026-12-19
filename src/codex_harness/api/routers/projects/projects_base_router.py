import platform
import sys

from litestar import Controller

from codex_harness import __version__
from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.checks.config import CONFIG_PATH
from codex_harness.doctor.check import Check
from codex_harness.doctor.quality_configuration_inspector import (
    QualityConfigurationInspector,
)
from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.project_options import ProjectOptions
from codex_harness.workspace.python_config import PythonConfig
from codex_harness.workspace.tool_environment import ToolEnvironment
from codex_harness.workspace.workspace import Workspace

from .project_info import ProjectInfo


class ProjectsBaseRouter(Controller):
    quality = QualityConfigurationInspector()

    def select_project(
        self,
        space: Workspace,
        project_id: str,
        tools: ToolEnvironment,
        catalog: RuleCatalog,
    ) -> ProjectInfo:
        project = space.open_workspace(project_id)
        info = self.describe_project(project, tools, catalog)
        space.activate(project)
        return info

    def describe_project(
        self, project: ProjectContext, tools: ToolEnvironment, catalog: RuleCatalog
    ) -> ProjectInfo:
        revision = project.revision()
        global_python = project.loader.merged_values()
        defaults = project.policy.defaults
        choices = None
        if project.global_scope:
            detected: tuple[str, ...] = ()
            local = {}
            settings = project.setup.global_settings(python=global_python)
        else:
            detected = project.policy.detector.detect(project.root)
            local = project.policy.local_values()
            if defaults.enabled and "languages" not in local:
                choices = local.get("language_overrides", {})
            settings = project.setup.settings(detected=detected)
        python = project.loader.mapping.merge(global_python, local.get("python", {}))
        draft = Draft(
            revision=revision,
            global_scope=project.global_scope,
            language_overrides=choices,
            settings=ProjectOptions.model_validate(settings.values()),
            python=PythonConfig.model_validate(python),
        )
        inherited = None
        if not project.global_scope and defaults.enabled:
            resolved = defaults.resolve(project.root, {}, detected)
            inherited = Draft(
                revision=revision,
                language_overrides={},
                settings=ProjectOptions.model_validate(resolved.values()),
                python=PythonConfig.model_validate(global_python),
            )
        checks = self._initial_checks(tools.codex, python)
        if revision != project.revision():
            raise ValueError("Configuration changed while reading. Reload the project.")
        return ProjectInfo(
            **project.ref.model_dump(),
            version=__version__,
            system=f"{platform.system()} {platform.release()}",
            python_version=platform.python_version(),
            executable=sys.executable,
            codex=tools.codex,
            node=tools.node_version(),
            managers=tools.managers,
            configured=project.configured,
            global_enabled=defaults.enabled,
            trusted=not project.global_scope
            and defaults.trusted_root(project.root) is not None,
            standalone=bool(local) and "inherit_global" not in local,
            overrides=sorted(local.keys() - {"schema_version", "inherit_global"}),
            inherited=inherited,
            detected=detected,
            draft=draft,
            defaults=catalog.defaults,
            checks=checks,
        )

    def _initial_checks(self, codex: str | None, python: dict) -> list[Check]:
        quality_check, _ = self.quality.inspect(CONFIG_PATH, values=python)
        return [
            quality_check,
            Check("Codex", "PASS" if codex else "UNKNOWN", codex or "Not on PATH"),
        ]
