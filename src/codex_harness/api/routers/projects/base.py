import platform
import sys

from litestar import Controller

from .... import __version__
from ....checks.config import CONFIG_PATH
from ....checks.config.transformations import merge
from ....checks.projects.parsing import project_values
from ....doctor.configuration import QualityConfigurationInspector
from ....doctor.schema import Check
from ...context import ProjectContext
from ...environment import ToolEnvironment
from ...project_schema import Draft, ProjectOptions, PythonConfig
from ...workspace import Workspace
from ..rules.catalog import RuleCatalog
from .schemas import ProjectInfo


class ProjectsBaseRouter(Controller):
    def select_project(
        self,
        space: Workspace,
        project_id: str,
        tools: ToolEnvironment,
        catalog: RuleCatalog,
    ) -> ProjectInfo:
        project = space.open_recent(project_id)
        info = self.describe_project(project, tools, catalog)
        space.activate(project)
        return info

    def describe_project(
        self, project: ProjectContext, tools: ToolEnvironment, catalog: RuleCatalog
    ) -> ProjectInfo:
        revision = project.revision()
        global_python = project.loader.merged_values()
        defaults = project.policy.defaults
        shared = Draft(
            revision=revision,
            global_scope=True,
            settings=ProjectOptions.model_validate(
                project_values(defaults.initial(project.root, global_python))
            ),
            python=PythonConfig.model_validate(global_python),
        )
        detected = project.detector.detect(project.root) if project.selected else ()
        local = project.policy.local_values() if project.selected else {}
        python = merge(global_python, local.get("python", {}))
        draft = shared
        if project.selected:
            settings = project.setup.settings(detected=detected)
            draft = Draft(
                revision=revision,
                settings=ProjectOptions.model_validate(project_values(settings)),
                python=PythonConfig.model_validate(python),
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
            selected=project.selected,
            global_enabled=defaults.enabled,
            trusted=defaults.trusted_root(project.root) is not None,
            standalone=bool(local) and "inherit_global" not in local,
            overrides=sorted(local.keys() - {"schema_version", "inherit_global"}),
            global_draft=shared,
            inherited=self._inherited(project, shared, detected),
            detected=detected,
            draft=draft,
            defaults=catalog.defaults,
            checks=checks,
        )

    def _inherited(
        self, project: ProjectContext, shared: Draft, detected: tuple[str, ...]
    ) -> Draft | None:
        if not project.selected or not project.policy.defaults.enabled:
            return None
        inherited = project.policy.defaults.resolve(project.root, {}, detected)
        return Draft(
            revision=shared.revision,
            settings=ProjectOptions.model_validate(project_values(inherited)),
            python=shared.python,
        )

    def _initial_checks(self, codex: str | None, python: dict) -> list[Check]:
        quality_check, _ = QualityConfigurationInspector().inspect(
            CONFIG_PATH, values=python
        )
        return [
            quality_check,
            Check("Codex", "PASS" if codex else "UNKNOWN", codex or "Not on PATH"),
        ]
