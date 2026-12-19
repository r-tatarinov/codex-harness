import asyncio

from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.agent.review.working_tree import WorkingTree
from codex_harness.workspace.project_context import ProjectContext

from .changes import Changes
from .file_view import FileView
from .quality import Quality


class ReviewRouter(Controller):
    TREE = WorkingTree

    @post("/changes/list", status_code=200)
    async def changes(
        self,
        project: NamedDependency[ProjectContext],
        agent: NamedDependency[Agent],
        data: JSONBody[Changes],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.review.changes(chat, data.mode, data.cursor, data.turn)

    @post("/changes/file", status_code=200)
    async def file(
        self,
        project: NamedDependency[ProjectContext],
        agent: NamedDependency[Agent],
        data: JSONBody[FileView],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        if not data.tree and data.path not in chat.previews:
            raise ValueError("Select a reviewed change or finding")
        tree = self.TREE(chat.root)
        return await asyncio.to_thread(
            tree.diff if data.tree else tree.preview, data.path
        )

    @post("/quality/report", status_code=200)
    async def report(
        self,
        project: NamedDependency[ProjectContext],
        agent: NamedDependency[Agent],
        data: JSONBody[Quality],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        report = await asyncio.to_thread(agent.review.findings, chat, data.turn)
        chat.previews.update(item["path"] for item in report["items"])
        return report
