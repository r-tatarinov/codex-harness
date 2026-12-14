from ..config.schema import ToolConfig
from ..projects.schema import FRONTEND_ANALYZERS, ProjectSettings
from .black.configuration import SPEC as BLACK
from .flake8.configuration import SPEC as FLAKE8
from .frontend.environment import FrontendEnvironment
from .frontend.installation import tool_packages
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


def frontend_tools(
    project: ProjectSettings, *, project_eslint: bool
) -> dict[str, ToolConfig]:
    options = {
        "root": project.root,
        "profile": project.profile,
        "stage": "file",
        "project_eslint": project_eslint,
        "prepare_nuxt": project.prepares_nuxt,
        "project_timeout": project.project_timeout,
        "rules": project.rules,
        "limits": project.limits,
    }
    environment = FrontendEnvironment(project.path)
    return {
        name: ToolConfig(
            name=name,
            enabled=name in project.analyzers,
            use_project_config=True,
            timeout_seconds=project.file_timeout,
            plugins=(),
            rules={},
            limits={},
            options={
                **options,
                "packages": sorted(tool_packages(name, project)),
                "tool_root": str(
                    environment.resolve(tool_packages(name, project))
                    if name in project.analyzers
                    else project.path
                ),
            },
        )
        for name in FRONTEND_ANALYZERS
    }
