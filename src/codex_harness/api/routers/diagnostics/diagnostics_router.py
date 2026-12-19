from litestar import get
from litestar.di import NamedDependency

from codex_harness.workspace.diagnostics_report import DiagnosticsReport
from codex_harness.workspace.project_context import ProjectContext

from .diagnostics_base_router import DiagnosticsBaseRouter


class DiagnosticsRouter(DiagnosticsBaseRouter):
    path = "/diagnostics"

    @get(sync_to_thread=False)
    def get(self, project: NamedDependency[ProjectContext]) -> DiagnosticsReport | None:
        return project.latest
