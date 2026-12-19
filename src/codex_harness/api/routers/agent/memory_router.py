from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .memory_choice import MemoryChoice
from .notes import Notes
from .thread_request import ThreadRequest
from .workspace_memory import WorkspaceMemory


class MemoryRouter(Controller):
    path = "/memory"

    @post("/notes", status_code=200, sync_to_thread=True)
    def notes(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Notes],
    ) -> dict:
        agent.threads.workspace_root(project, data.workspace)
        if data.text is not None:
            agent.memory.save(data.workspace, data.text)
        return {"text": agent.memory.notes(data.workspace)}

    @post("/workspace", status_code=200, sync_to_thread=True)
    def preference(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[WorkspaceMemory],
    ) -> dict:
        if data.workspace == "global":
            raise ValueError("Select a project for this setting")
        agent.threads.workspace_root(project, data.workspace)
        return {"enabled": agent.memory.workspace(data.workspace, data.enabled)}

    @post("/summary", status_code=200)
    async def summary(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadRequest],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        if not agent.memory.enabled(chat):
            raise ValueError("Memory is disabled")
        return await agent.server.call("thread/memory/read", threadId=chat.id)

    @post("/native", status_code=200)
    async def change(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[MemoryChoice],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.memory.native(chat, data.enabled)
