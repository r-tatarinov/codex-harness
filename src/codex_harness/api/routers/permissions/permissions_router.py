from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .permission_apply import PermissionApply
from .permission_preview import PermissionPreview
from .permission_read import PermissionRead


class PermissionsRouter(Controller):
    path = "/permissions"

    @post("/read", status_code=200)
    async def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionRead],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.access.read(
            root, chat, general=data.draft and data.workspace == "global"
        )

    @post("/preview", status_code=200)
    async def preview(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionPreview],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.access.preview(root, chat, data.values, data.mode)

    @post("/apply", status_code=200)
    async def apply(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionApply],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        agent.configuration_idle(root, chat)
        return await agent.access.apply(
            root, chat, data.values, data.mode, data.revision
        )
