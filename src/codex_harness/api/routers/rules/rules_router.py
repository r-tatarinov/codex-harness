from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_context import ProjectContext

from .rule import Rule
from .rule_catalog import RuleCatalog
from .rules_base_router import RulesBaseRouter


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
