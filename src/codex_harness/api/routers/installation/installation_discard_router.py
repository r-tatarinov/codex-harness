from litestar import post
from litestar.di import NamedDependency

from codex_harness.workspace.operation import Operation
from codex_harness.workspace.workspace import Workspace

from .installation_base_router import InstallationBaseRouter


class InstallationDiscardRouter(InstallationBaseRouter):
    path = "/installation/discard"

    @post(status_code=200, sync_to_thread=True)
    def post(self, locked: NamedDependency[Workspace]) -> Operation:
        return locked.current.discard_installation()
