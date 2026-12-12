from litestar import get
from litestar.di import NamedDependency

from ...context import ProjectContext
from .base import PolicyBaseRouter
from .schemas import PolicyStatus


class PolicyRouter(PolicyBaseRouter):
    path = "/policy"

    @get(sync_to_thread=True)
    def get(self, project: NamedDependency[ProjectContext]) -> PolicyStatus:
        return self.get_policy_status(project)
