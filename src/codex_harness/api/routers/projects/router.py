from litestar import get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...context import ProjectContext
from ...environment import ToolEnvironment
from ...project_schema import ProjectRef
from ...workspace import Workspace
from ..rules.catalog import RuleCatalog
from .base import ProjectsBaseRouter
from .schemas import ProjectInfo, Selection


class ProjectsRouter(ProjectsBaseRouter):
    path = "/projects"

    @get(sync_to_thread=True)
    def get(self, space: NamedDependency[Workspace]) -> list[ProjectRef]:
        return space.projects()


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


class SelectProjectRouter(ProjectsBaseRouter):
    path = "/projects/select"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[Selection],
        locked: NamedDependency[Workspace],
        tools: NamedDependency[ToolEnvironment],
        catalog: NamedDependency[RuleCatalog],
    ) -> ProjectInfo:
        return self.select_project(locked, data.id, tools, catalog)
