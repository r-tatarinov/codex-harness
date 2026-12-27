from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .history_page import HistoryPage
from .item_output import ItemOutput
from .new_thread import NewThread
from .thread_change import ThreadChange
from .thread_command import ThreadCommand
from .thread_listing import ThreadListing


class ThreadsRouter(Controller):
    path = "/threads"

    @post("/list", status_code=200)
    async def history(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadListing],
    ) -> dict:
        await agent.server.connect()
        return await agent.threads.list_threads(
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
        chat = await agent.sessions.create(
            project, data.workspace, data.mcp, data.access, data.confirmed, data.profile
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
            await agent.sessions.refresh_settings(chat)
        page = await agent.turns.list_turns(chat, data.cursor, data.direction)
        return page | chat.state() | {"workspace": chat.workspace}

    @post("/inputs", status_code=200)
    async def inputs(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[HistoryPage],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.turns.inputs(chat, data.cursor)

    @post("/command", status_code=200)
    async def command(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadCommand],
    ) -> dict:
        return await agent.command(project, data.thread, data.action, data.instructions)

    @post("/output", status_code=200)
    async def output(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ItemOutput],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.turns.output(chat, data.turn, data.item, data.page)

    @post("/manage", status_code=200)
    async def manage(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadChange],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.sessions.manage(chat, data.action, data.title, data.confirmed)
        return {}
