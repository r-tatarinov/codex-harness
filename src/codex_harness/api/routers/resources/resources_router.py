from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace

from .deletion_confirmation import DeletionConfirmation
from .monitor import Monitor
from .storage_record import StorageRecord
from .storage_selection import StorageSelection


class ResourcesRouter(Controller):
    @post("/resources", status_code=200)
    async def metrics(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Monitor],
    ) -> dict:
        return await agent.metrics(project, data.thread, data.workspace)

    @post("/storage", status_code=200, sync_to_thread=True)
    def scan(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[WorkspaceScope],
    ) -> dict:
        root = agent.threads.workspace_root(project, data.workspace)
        return agent.storage.scan(root, data.workspace == "global")

    @post("/storage/read", status_code=200, sync_to_thread=True)
    def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[StorageRecord],
    ) -> dict:
        root = agent.threads.workspace_root(project, data.workspace)
        return agent.storage.read(root, data.workspace == "global", data.key)

    @post("/storage/preview", status_code=200, sync_to_thread=True)
    def preview(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[StorageSelection],
    ) -> dict:
        root = agent.threads.workspace_root(project, data.workspace)
        return agent.storage.preview(root, data.workspace == "global", set(data.keys))

    @post("/storage/remove", status_code=200, sync_to_thread=True)
    def remove(
        self,
        agent: NamedDependency[Agent],
        locked: NamedDependency[Workspace],
        data: JSONBody[DeletionConfirmation],
    ) -> dict:
        if agent.busy:
            raise ValueError("Wait for active work to finish")
        return agent.storage.remove(
            agent.threads.workspace_root(locked.current, data.workspace), data.key
        )
