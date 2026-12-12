from litestar import get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ....checks.analyzers.schema import ToolFinding
from ...context import ProjectContext
from ...state import DiagnosticsReport
from ...workspace import Workspace
from .base import DiagnosticsBaseRouter
from .schemas import Consent, FileSelection


class DiagnosticsRouter(DiagnosticsBaseRouter):
    path = "/diagnostics"

    @get(sync_to_thread=False)
    def get(self, project: NamedDependency[ProjectContext]) -> DiagnosticsReport | None:
        return project.latest


class RunDiagnosticsRouter(DiagnosticsBaseRouter):
    path = "/diagnostics/run"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self, data: JSONBody[Consent], locked: NamedDependency[Workspace]
    ) -> DiagnosticsReport:
        return locked.current.diagnose()


class CheckFilesRouter(DiagnosticsBaseRouter):
    path = "/diagnostics/check"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self, data: JSONBody[FileSelection], locked: NamedDependency[Workspace]
    ) -> list[ToolFinding]:
        return self.check_files(locked.current, data.files)
