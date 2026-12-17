from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...agent.service import Agent
from ...context import ProjectContext
from .schemas import PermissionApply, PermissionPreview, PermissionScope


class PermissionsRouter(Controller):
    path = "/permissions"

    @post("/read", status_code=200)
    async def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionScope],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.permissions.read(root, chat)

    @post("/preview", status_code=200)
    async def preview(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionPreview],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.permissions.preview(root, chat, data.values)

    @post("/apply", status_code=200)
    async def apply(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionApply],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        if (
            chat is None
            and root is not None
            and any(
                item.root == root and (item.turn or item.starting)
                for item in agent.events.threads.values()
            )
        ):
            raise ValueError(
                "Finish active workspace tasks before changing the project configuration. Chat permission overrides can change now."
            )
        return await agent.permissions.apply(root, chat, data.values, data.revision)
