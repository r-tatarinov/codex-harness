from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.tool_environment import ToolEnvironment

from .analyzers_base_router import AnalyzersBaseRouter
from .catalog import Catalog
from .catalog_request import CatalogRequest


class AnalyzersRouter(AnalyzersBaseRouter):
    path = "/analyzers"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[CatalogRequest],
        project: NamedDependency[ProjectContext],
        tools: NamedDependency[ToolEnvironment],
    ) -> Catalog:
        return self.get_analyzers(project, tools, data)
