from litestar import get
from litestar.di import NamedDependency

from codex_harness.workspace.project_context import ProjectContext

from .policy_base_router import PolicyBaseRouter
from .policy_status import PolicyStatus


class PolicyRouter(PolicyBaseRouter):
    path = "/policy"

    @get(sync_to_thread=True)
    def get(self, project: NamedDependency[ProjectContext]) -> PolicyStatus:
        return self.get_policy_status(project)
