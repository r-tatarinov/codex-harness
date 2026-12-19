from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody
from litestar.response import Stream

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .chat_scope import ChatScope
from .file_search import FileSearch
from .reply import Reply
from .thread_request import ThreadRequest
from .workspace_scope import WorkspaceScope


class AgentRouter(Controller):
    @get("/agent/status")
    async def status(self, agent: NamedDependency[Agent]) -> dict:
        return await agent.status()

    @post("/agent/defaults", status_code=200)
    async def defaults(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[WorkspaceScope],
    ) -> dict:
        return await agent.defaults(project, data.workspace)

    @post("/agent/apps", status_code=200)
    async def apps(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ChatScope],
    ) -> dict:
        _, chat = await agent.scope(project, data.workspace, data.thread)
        async with agent.sessions.connection(chat):
            return {"apps": await agent.apps.catalog(data.thread)}

    @post("/agent/files", status_code=200)
    async def files(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[FileSearch],
    ) -> dict:
        root, _ = await agent.scope(project, data.workspace, data.thread)
        return {"files": await agent.files.search(root, data.query)}

    @post("/agent/hooks", status_code=200)
    async def hooks(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[WorkspaceScope],
    ) -> dict:
        await agent.server.connect()
        return await agent.threads.hooks(project, data.workspace)

    @post("/events", status_code=200)
    async def events(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadRequest],
    ) -> Stream:
        chat = await agent.thread(project, data.thread)
        return Stream(agent.stream(chat), media_type="text/event-stream")

    @post("/approvals/respond", status_code=200)
    async def respond(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Reply],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        agent.approvals.respond(
            chat, data.key, data.accept, data.answers, data.decision
        )
        agent.events.approvals(chat)
        return {}
