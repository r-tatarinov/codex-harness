from codex_harness.checks.analyzers.black.configuration import SPEC as BLACK
from codex_harness.checks.analyzers.flake8.configuration import SPEC as FLAKE8
from codex_harness.checks.analyzers.frontend.frontend_dependencies import (
    FrontendDependencies,
)
from codex_harness.checks.analyzers.mypy.configuration import SPEC as MYPY
from codex_harness.checks.analyzers.pylint.configuration import SPEC as PYLINT
from codex_harness.checks.analyzers.ruff.ruff_options import SPEC as RUFF
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.projects.project_settings import (
    FRONTEND_ANALYZERS,
    ProjectSettings,
)

CONFIGURATIONS = {
    "ruff": RUFF,
    "flake8": FLAKE8,
    "pylint": PYLINT,
    "black": BLACK,
    "mypy": MYPY,
}


class FrontendCatalog:
    FRONTEND_DEPENDENCIES = FrontendDependencies

    def __init__(self, project: ProjectSettings) -> None:
        self.project = project
        self.dependencies = self.FRONTEND_DEPENDENCIES(project)

    def tools(self, *, project_eslint: bool) -> dict[str, ToolConfig]:
        options = {
            "root": self.project.root,
            "profile": self.project.profile,
            "stage": "file",
            "project_eslint": project_eslint,
            "prepare_nuxt": self.project.prepares_nuxt,
            "project_timeout": self.project.project_timeout,
            "rules": self.project.rules,
            "limits": self.project.limits,
        }
        environment = self.dependencies.environment
        tools: dict[str, ToolConfig] = {}
        active = self.project.frontend_analyzers
        for name in FRONTEND_ANALYZERS:
            packages = self.dependencies.tool_packages(name)
            tools[name] = ToolConfig(
                name=name,
                enabled=name in active,
                use_project_config=True,
                timeout_seconds=self.project.file_timeout,
                plugins=(),
                rules={},
                limits={},
                options={
                    **options,
                    "packages": sorted(packages),
                    "tool_root": str(
                        environment.resolve(packages)
                        if name in active
                        else self.project.path
                    ),
                },
            )
        return tools
