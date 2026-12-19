from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.routers.permissions.permission_scope import PermissionScope
from codex_harness.workspace.project_context import ProjectContext

from .mcp_action import McpAction
from .mcp_apply import McpApply
from .mcp_auth import McpAuth
from .mcp_catalog import McpCatalog
from .mcp_change import McpChange


class McpRouter(Controller):
    path = "/mcp"

    @post("/read", status_code=200)
    async def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[PermissionScope],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.mcp.read(root, chat)

    @post("/preview", status_code=200)
    async def preview(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[McpChange],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.mcp.preview(root, chat, data)

    @post("/apply", status_code=200)
    async def apply(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[McpApply],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        agent.configuration_idle(root, chat)
        return await agent.mcp.apply(root, chat, data, data.revision)

    @post("/catalog", status_code=200)
    async def catalog(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[McpCatalog],
    ) -> dict:
        _, chat = await agent.scope(project, data.workspace, data.thread)
        async with agent.sessions.connection(chat):
            return await agent.mcp.servers.catalog(chat, data.server)

    @post("/reload", status_code=200)
    async def reload(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[McpAction],
    ) -> dict:
        _, chat = await agent.scope(project, data.workspace, data.thread)
        return await agent.mcp.servers.reload(chat)

    @post("/auth", status_code=200)
    async def auth(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[McpAuth],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        async with agent.sessions.connection(chat):
            if data.operation == "logout":
                return await agent.mcp.servers.logout(root, chat, data.server)
            return await agent.mcp.servers.login(chat, data.server)
