from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.workspace.tool_environment import ToolEnvironment
from codex_harness.workspace.workspace import Workspace

from .project_info import ProjectInfo
from .project_selection import ProjectSelection
from .projects_base_router import ProjectsBaseRouter


class SelectProjectRouter(ProjectsBaseRouter):
    path = "/projects/select"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[ProjectSelection],
        locked: NamedDependency[Workspace],
        tools: NamedDependency[ToolEnvironment],
        catalog: NamedDependency[RuleCatalog],
    ) -> ProjectInfo:
        return self.select_project(locked, data.id, tools, catalog)
