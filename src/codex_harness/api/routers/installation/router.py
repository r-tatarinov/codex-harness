from litestar import Response, get, post
from litestar.background_tasks import BackgroundTask
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...context import ProjectContext
from ...environment import ToolEnvironment
from ...project_schema import Draft
from ...state import Operation, Preview
from ...workspace import Workspace
from ..rules.catalog import RuleCatalog
from .base import InstallationBaseRouter
from .schemas import Confirmation


class InstallationStatusRouter(InstallationBaseRouter):
    path = "/installation/status"

    @get(sync_to_thread=False)
    def get(self, project: NamedDependency[ProjectContext]) -> Operation:
        return project.operation


class InstallationPreviewRouter(InstallationBaseRouter):
    path = "/installation/preview"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[Draft],
        locked: NamedDependency[Workspace],
        catalog: NamedDependency[RuleCatalog],
        tools: NamedDependency[ToolEnvironment],
    ) -> Preview:
        return self.preview_installation(locked.current, catalog, tools, data)


class InstallationDiscardRouter(InstallationBaseRouter):
    path = "/installation/discard"

    @post(status_code=200, sync_to_thread=True)
    def post(self, locked: NamedDependency[Workspace]) -> Operation:
        return locked.current.discard_installation()


class InstallationApplyRouter(InstallationBaseRouter):
    path = "/installation/apply"

    @post(status_code=202, sync_to_thread=True)
    def post(
        self, data: JSONBody[Confirmation], locked: NamedDependency[Workspace]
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
