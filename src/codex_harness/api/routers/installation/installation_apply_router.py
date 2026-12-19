from litestar import Response, post
from litestar.background_tasks import BackgroundTask
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.workspace.operation import Operation
from codex_harness.workspace.workspace import Workspace

from .installation_base_router import InstallationBaseRouter
from .installation_confirmation import InstallationConfirmation


class InstallationApplyRouter(InstallationBaseRouter):
    path = "/installation/apply"

    @post(status_code=202, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[InstallationConfirmation],
        locked: NamedDependency[Workspace],
    ) -> Response[Operation]:
        project = locked.current
        preview, plan, draft = self.confirm_installation(project, data)
        if data.action == "save" and preview.required_actions:
            return Response(content=project.save_draft(draft), status_code=200)
        operation = project.start_installation(plan)
        return Response(
            content=operation,
            status_code=202,
            background=BackgroundTask(project.apply_installation, plan, draft),
        )
