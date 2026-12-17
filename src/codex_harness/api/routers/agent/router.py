from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody
from litestar.response import Stream

from ...agent.service import Agent
from ...context import ProjectContext
from .schemas import (
    Change,
    Goal,
    HistoryPage,
    ItemOutput,
    Listing,
    MemoryChoice,
    NewThread,
    Notes,
    Prompt,
    QuestionReply,
    Reply,
    Steering,
    Thread,
    WorkspaceMemory,
    WorkspaceScope,
)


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

    @post("/agent/hooks", status_code=200)
    async def hooks(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[WorkspaceScope],
    ) -> dict:
        await agent.server.connect()
        return await agent.history.hooks(project, data.workspace)

    @post("/events", status_code=200)
    async def events(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Thread],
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


class ThreadsRouter(Controller):
    path = "/threads"

    @post("/list", status_code=200)
    async def history(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Listing],
    ) -> dict:
        await agent.server.connect()
        return await agent.history.list_threads(
            project, data.archived, data.search, data.cursor
        )

    @post("/new")
    async def create(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[NewThread],
    ) -> dict:
        await agent.server.connect()
        chat = await agent.history.create(
            project, data.workspace, data.mcp, data.access, data.confirmed
        )
        return {
            "id": chat.id,
            "workspace": chat.workspace,
            "model": chat.model,
            "effort": chat.effort,
        }

    @post("/read", status_code=200)
    async def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[HistoryPage],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        if data.cursor is None:
            await agent.history.refresh_settings(chat)
        page = await agent.history.turns(chat, data.cursor, data.direction)
        return page | chat.state() | {"workspace": chat.workspace}

    @post("/output", status_code=200)
    async def output(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ItemOutput],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.history.output(chat, data.turn, data.item, data.page)

    @post("/manage", status_code=200)
    async def manage(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Change],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.history.manage(chat, data.action, data.title, data.confirmed)
        return {}


class TurnsRouter(Controller):
    path = "/turns"

    @post("/start", status_code=202)
    async def start(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Prompt],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.start(
            chat,
            data.text,
            data.model,
            data.effort,
            data.mode,
            [(f.name, f.value) for f in data.files],
            data.plan,
            client_id=data.client_id,
            skills=data.skills,
        )

    @post("/steer", status_code=200)
    async def steer(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Steering],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.steer(
            chat,
            data.turn,
            data.text,
            [(f.name, f.value) for f in data.files],
            client_id=data.client_id,
            skills=data.skills,
        )

    @post("/answer", status_code=200)
    async def answer(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[QuestionReply],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.answer(
            chat, data.item, data.turn, data.answers, data.model, data.effort, data.mode
        )
        return {}

    @post("/stop", status_code=200)
    async def stop(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Thread],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.stop(chat)
        return {}

    @post("/goal", status_code=200)
    async def goal(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Goal],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        if data.objective is None:
            return await agent.server.call("thread/goal/get", threadId=chat.id)
        return await agent.goal(chat, data.objective, data.budget)


class MemoryRouter(Controller):
    path = "/memory"

    @post("/notes", status_code=200, sync_to_thread=True)
    def notes(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Notes],
    ) -> dict:
        agent.history.workspace_root(project, data.workspace)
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
        agent.history.workspace_root(project, data.workspace)
        return {"enabled": agent.memory.workspace(data.workspace, data.enabled)}

    @post("/summary", status_code=200)
    async def summary(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Thread],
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
