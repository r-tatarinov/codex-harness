from codex_harness.checks.analyzers.frontend.installation import FrontendDependencies

from ..config.schema import ToolConfig
from ..projects.schema import FRONTEND_ANALYZERS, ProjectSettings
from .black.configuration import SPEC as BLACK
from .flake8.configuration import SPEC as FLAKE8
from .mypy.configuration import SPEC as MYPY
from .pylint.configuration import SPEC as PYLINT
from .ruff.configuration import SPEC as RUFF

CONFIGURATIONS = {
    "ruff": RUFF,
    "flake8": FLAKE8,
    "pylint": PYLINT,
    "black": BLACK,
    "mypy": MYPY,
}


class FrontendCatalog:
    def __init__(self, project: ProjectSettings) -> None:
        self.project = project
        self.dependencies = FrontendDependencies(project)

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
