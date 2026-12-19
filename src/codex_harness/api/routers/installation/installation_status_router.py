from litestar import get
from litestar.di import NamedDependency

from codex_harness.workspace.operation import Operation
from codex_harness.workspace.project_context import ProjectContext

from .installation_base_router import InstallationBaseRouter


class InstallationStatusRouter(InstallationBaseRouter):
    path = "/installation/status"

    @get(sync_to_thread=False)
    def get(self, project: NamedDependency[ProjectContext]) -> Operation:
        return project.operation
