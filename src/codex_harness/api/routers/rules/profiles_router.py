from litestar import get
from litestar.di import NamedDependency

from .quality_profile import QualityProfile
from .rule_catalog import RuleCatalog
from .rules_base_router import RulesBaseRouter


class ProfilesRouter(RulesBaseRouter):
    path = "/profiles"

    @get(sync_to_thread=False)
    def get(self, catalog: NamedDependency[RuleCatalog]) -> list[QualityProfile]:
        return catalog.profiles()
