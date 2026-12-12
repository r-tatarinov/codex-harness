from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...context import ProjectContext
from ...environment import ToolEnvironment
from .base import AnalyzersBaseRouter
from .schemas import Catalog, CatalogRequest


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
