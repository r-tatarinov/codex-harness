from litestar import get
from litestar.di import NamedDependency

from codex_harness.installation.hook_registration_status import HookRegistrationStatus
from codex_harness.workspace.project_context import ProjectContext

from .hooks_base_router import HooksBaseRouter


class HooksRouter(HooksBaseRouter):
    path = "/hooks"

    @get(sync_to_thread=True)
    def get(
        self, project: NamedDependency[ProjectContext]
    ) -> tuple[HookRegistrationStatus, ...]:
        return self.get_hooks(project)
