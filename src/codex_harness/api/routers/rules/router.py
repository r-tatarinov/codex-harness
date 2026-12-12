from litestar import get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...context import ProjectContext
from ...project_schema import Draft
from .base import RulesBaseRouter
from .catalog import RuleCatalog
from .schemas import Profile, Rule


class ProfilesRouter(RulesBaseRouter):
    path = "/profiles"

    @get(sync_to_thread=False)
    def get(self, catalog: NamedDependency[RuleCatalog]) -> list[Profile]:
        return catalog.profiles()


class RulesRouter(RulesBaseRouter):
    path = "/rules"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[Draft],
        project: NamedDependency[ProjectContext],
        catalog: NamedDependency[RuleCatalog],
    ) -> list[Rule]:
        return self.get_rules(project, catalog, data)
