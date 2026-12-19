from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.workspace.diagnostics_report import DiagnosticsReport
from codex_harness.workspace.workspace import Workspace

from .consent import Consent
from .diagnostics_base_router import DiagnosticsBaseRouter


class RunDiagnosticsRouter(DiagnosticsBaseRouter):
    path = "/diagnostics/run"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self, data: JSONBody[Consent], locked: NamedDependency[Workspace]
    ) -> DiagnosticsReport:
        return locked.current.diagnose()
