from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.workspace.workspace import Workspace

from .diagnostics_base_router import DiagnosticsBaseRouter
from .file_selection import FileSelection


class CheckFilesRouter(DiagnosticsBaseRouter):
    path = "/diagnostics/check"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self, data: JSONBody[FileSelection], locked: NamedDependency[Workspace]
    ) -> list[ToolFinding]:
        return self.check_files(locked.current, data.files)
