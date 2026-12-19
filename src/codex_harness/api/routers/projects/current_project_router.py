from litestar import get
from litestar.di import NamedDependency

from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.tool_environment import ToolEnvironment

from .project_info import ProjectInfo
from .projects_base_router import ProjectsBaseRouter


class CurrentProjectRouter(ProjectsBaseRouter):
    path = "/projects/current"

    @get(sync_to_thread=True)
    def get(
        self,
        project: NamedDependency[ProjectContext],
        tools: NamedDependency[ToolEnvironment],
        catalog: NamedDependency[RuleCatalog],
    ) -> ProjectInfo:
        return self.describe_project(project, tools, catalog)
