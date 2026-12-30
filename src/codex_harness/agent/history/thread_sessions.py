import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from codex_harness.agent.conversations.agent_events import AgentEvents
from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.conversations.orchestration import Orchestration
from codex_harness.agent.mcp.mcp import Mcp
from codex_harness.agent.mcp.mcp_override import McpOverride
from codex_harness.agent.memory.memory import Memory
from codex_harness.agent.permissions.access_mode import ACCESS_MODES, AccessMode
from codex_harness.agent.permissions.permission_values import PermissionValues
from codex_harness.agent.permissions.permissions import Permissions
from codex_harness.orchestration.profile_selection import ProfileSelection
from codex_harness.orchestration.turn_routing import TurnRouting
from codex_harness.workspace.project_context import ProjectContext

from .rollout_file import RolloutFile
from .thread_catalog import ThreadCatalog


class ThreadSessions:
    ROLLOUT = RolloutFile

    def __init__(
        self,
        catalog: ThreadCatalog,
        server: AppServer,
        events: AgentEvents,
        memory: Memory,
        permissions: Permissions,
        mcp: Mcp,
        orchestration: Orchestration,
    ) -> None:
        self.catalog = catalog
        self.server = server
        self.events = events
        self.memory = memory
        self.permissions = permissions
        self.mcp = mcp
        self.orchestration = orchestration

    async def create(
        self,
        project: ProjectContext,
        workspace: str,
        mcp: list[McpOverride] | None = None,
        access: AccessMode | None = None,
        confirmed: bool = False,
        profile: str = "inherit",
    ) -> Conversation:
        if access is not None and not confirmed:
            raise ValueError("Confirm the selected access mode")
        root = await asyncio.to_thread(self.catalog.new_root, project, workspace)
        enabled = workspace != "global" and self.memory.workspace(workspace)
        route = await self.orchestration.read(workspace, root, None, profile)
        options = await self.options(workspace, enabled)
        options["config"].update(route.config)
        if mcp:
            options["config"].update(await self.mcp.initial(root, mcp))
        started, selected = await self._start(
            root, workspace, options, mcp or [], access
        )
        values = ACCESS_MODES[access] if access not in (None, "inherit") else None
        return await self._created(
            started, root, workspace, enabled, values, selected, route
        )

    async def fork(self, project: ProjectContext, source: Conversation) -> Conversation:
        root = source.root
        if source.workspace == "global":
            root = await asyncio.to_thread(
                self.catalog.new_root, project, source.workspace
            )
        enabled = self.memory.enabled(source)
        options = await self.options(source.workspace, enabled)
        route = await self.orchestration.read(source.workspace, source.root, source.id)
        options["config"].update(route.config)
        snapshot = await self.permissions.snapshot(source.root, source)
        options.update(self.permissions.parameters(source, snapshot).thread)
        selected = await asyncio.to_thread(self.mcp.selection, source)
        if selected:
            options["config"].update(await self.mcp.initial(root, selected))
        if source.model:
            options["model"] = source.model
        if source.effort:
            options["config"]["model_reasoning_effort"] = source.effort
        started = await self.server.call(
            "thread/fork",
            threadId=source.id,
            cwd=str(root),
            excludeTurns=True,
            deferGoalContinuation=True,
            **options,
        )
        values = (
            PermissionValues.model_validate(snapshot.values)
            if snapshot.values
            else None
        )
        return await self._created(
            started, root, source.workspace, enabled, values, selected, route
        )

    async def _created(
        self,
        started: dict,
        root: Path,
        workspace: str,
        enabled: bool,
        values: PermissionValues | None,
        selected: list[McpOverride],
        route: TurnRouting,
    ) -> Conversation:
        if Path(started["cwd"]) != root or Path(started["thread"]["cwd"]) != root:
            raise ValueError("Unexpected Codex working directory")
        chat = self._register(started["thread"], workspace)
        chat.configure(started)
        chat.loaded = True
        chat.memory = enabled
        chat.agent_config = route.config
        await self._save_initial(chat, values, selected, route.selection)
        return chat

    async def _start(
        self,
        root: Path,
        workspace: str,
        options: dict,
        selected: list[McpOverride],
        access: AccessMode | None,
    ) -> tuple[dict, list[McpOverride]]:
        if access in (None, "inherit"):
            started = await self.server.call("thread/start", cwd=str(root), **options)
            return started, selected
        snapshot = await self.permissions.snapshot(root)
        values = ACCESS_MODES[access]
        self.permissions.validate(snapshot, values, None, general=workspace == "global")
        requested = values.model_dump(exclude_none=True)
        snapshot.values = requested
        snapshot.effective.update(requested)
        started = await self.server.call(
            "thread/start", cwd=str(root), ephemeral=True, **options
        )
        probe = self._register(started["thread"], workspace)
        probe.loaded = True
        try:
            mcp, selected = await self.mcp.initial_access(
                snapshot.native, probe, selected, access
            )
            options["config"].update(mcp)
            options.update(self.permissions.parameters(probe, snapshot).thread)
            started = await self.server.call("thread/start", cwd=str(root), **options)
            return started, selected
        finally:
            await self._unsubscribe(probe)
            self.events.threads.pop(probe.id, None)

    async def _save_initial(
        self,
        chat: Conversation,
        values: PermissionValues | None,
        selected: list[McpOverride],
        profile: ProfileSelection,
    ) -> None:
        try:
            if values is not None:
                await asyncio.to_thread(self.permissions.save_initial, chat, values)
            if selected:
                await asyncio.to_thread(self.mcp.save_initial, chat, selected)
            if profile.choice != "inherit" or profile.last:
                await asyncio.to_thread(
                    self.orchestration.store.save_initial,
                    chat.workspace,
                    chat.id,
                    profile,
                )
        except (OSError, ValueError):
            await self._unsubscribe(chat)
            await asyncio.to_thread(self.permissions.forget, chat)
            await asyncio.to_thread(self.mcp.forget, chat)
            self.events.threads.pop(chat.id, None)
            raise

    async def resolve(self, project: ProjectContext, thread: str) -> Conversation:
        chat = self.events.threads.get(thread)
        roots = await asyncio.to_thread(self.catalog.roots, project)
        if chat is None:
            result = await self.server.call(
                "thread/read", threadId=thread, includeTurns=False
            )
            raw = result["thread"]
            owner = self.catalog.owner(Path(raw["cwd"]), roots, project)
            if not owner or raw["id"] != thread:
                raise ValueError("Thread outside this workspace")
            chat = self._register(raw, owner)
        elif self.catalog.owner(chat.root, roots, project) != chat.workspace:
            raise ValueError("Thread outside this workspace")
        if chat.root.resolve() != chat.root or not chat.root.is_dir():
            raise ValueError("Workspace changed or unavailable")
        return chat

    def _register(self, raw: dict, owner: str) -> Conversation:
        chat = Conversation(
            raw["id"],
            Path(raw["cwd"]),
            owner,
            paginated=raw.get("historyMode") == "paginated",
        )
        if raw.get("path"):
            chat.rollout = Path(raw["path"])
        chat.configure(raw)
        return self.events.threads.setdefault(chat.id, chat)

    @asynccontextmanager
    async def connection(self, chat: Conversation | None) -> AsyncIterator[None]:
        if chat is not None and not chat.loaded:
            await self.resume(chat)
        try:
            yield
        finally:
            if chat is not None:
                await self.release(chat)

    async def resume(
        self, chat: Conversation, route: TurnRouting | None = None
    ) -> dict:
        async with chat.lifecycle:
            if route is None:
                route = await self.orchestration.read(
                    chat.workspace, chat.root, chat.id
                )
            return await self._resume(chat, route.config)

    async def release(self, chat: Conversation) -> None:
        async with chat.lifecycle:
            if self._in_use(chat):
                return
            if chat.loaded and chat.started.is_set() and not chat.rollout:
                await self.refresh_settings(chat)
                if self._in_use(chat):
                    return
            if chat.loaded and chat.rollout and chat.rollout.is_file():
                await self._unsubscribe(chat)

    def _in_use(self, chat: Conversation) -> bool:
        return chat.busy or chat in self.events.listeners.values()

    async def refresh_settings(self, chat: Conversation) -> None:
        if chat.loaded and not chat.rollout and not chat.started.is_set():
            return
        response = await self.server.call(
            "thread/read", threadId=chat.id, includeTurns=False
        )
        thread = response["thread"]
        chat.configure(thread)
        if thread.get("path"):
            chat.rollout = Path(thread["path"])
        if chat.loaded or not chat.rollout or "serviceTier" in thread:
            return
        tier = await asyncio.to_thread(self._saved_tier, chat.rollout, chat.id)
        if not chat.loaded:
            chat.service_tier = tier

    def _saved_tier(self, path: Path, thread_id: str) -> str | None:
        try:
            file = self.ROLLOUT(path, self.server.home)
            return file.service_tier(thread_id)
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return None

    async def _resume(self, chat: Conversation, agent_config: dict) -> dict:
        enabled = self.memory.enabled(chat)
        permissions = await self.permissions.runtime(chat)
        mcp, mcp_revision = await asyncio.to_thread(self.mcp.overrides, chat)
        if (
            chat.loaded
            and chat.agent_config == agent_config
            and chat.memory == enabled
            and chat.permission_revision == permissions.revision
            and chat.mcp_revision == mcp_revision
        ):
            return {}
        if chat.agents.turns:
            raise ValueError(
                "Wait for active subagents before changing the thread configuration"
            )
        if chat.loaded and (not chat.rollout or not chat.rollout.is_file()):
            if chat.mcp_revision != mcp_revision:
                raise ValueError(
                    "Codex cannot reconfigure MCP in an empty session. Choose MCP servers before creating a new chat."
                )
            if chat.memory != enabled:
                await self.memory.set_mode(chat, enabled)
            return permissions.turn
        if chat.loaded:
            await self._unsubscribe(chat)
        options = await self.options(chat.workspace, enabled)
        options["config"].update(mcp)
        options["config"].update(agent_config)
        options.update(permissions.thread)
        response = await self.server.call(
            "thread/resume",
            threadId=chat.id,
            excludeTurns=True,
            **options,
        )
        if Path(response["cwd"]) != chat.root:
            raise ValueError("Thread root changed")
        if chat.workspace != "global" and (enabled or chat.memory):
            await self.memory.set_mode(chat, enabled)
        chat.loaded = True
        chat.agent_config = agent_config
        chat.permission_revision = permissions.revision
        chat.mcp_revision = mcp_revision
        chat.configure(response)
        return {}

    async def options(self, workspace: str, memory: bool) -> dict:
        config: dict[str, object] = {
            "features.memories": memory,
            "memories.use_memories": memory,
            "memories.generate_memories": memory,
        }
        if workspace != "global":
            return {"config": config}
        current = await self.server.call("config/read", includeLayers=False)
        if current["config"].get("sandbox_mode") == "read-only":
            return {"sandbox": "read-only", "config": config}
        config.update(
            {
                "sandbox_workspace_write.network_access": False,
                "sandbox_workspace_write.exclude_slash_tmp": True,
                "sandbox_workspace_write.exclude_tmpdir_env_var": True,
                "sandbox_workspace_write.writable_roots": [],
            }
        )
        return {"sandbox": "workspace-write", "config": config}

    async def _unsubscribe(self, chat: Conversation) -> None:
        chat.unloaded.clear()
        result = await self.server.call("thread/unsubscribe", threadId=chat.id)
        if result.get("status") in {"notLoaded", "notSubscribed"}:
            chat.loaded = False
            return
        await asyncio.wait_for(chat.unloaded.wait(), 10)

    async def manage(
        self, chat: Conversation, action: str, title: str, confirmed: bool
    ) -> None:
        if chat.busy:
            raise ValueError("Wait for this turn to finish")
        if action == "rename":
            if not title.strip():
                raise ValueError("A title is required")
            await self.server.call(
                "thread/name/set", threadId=chat.id, name=title.strip()
            )
            return
        if action == "delete" and not confirmed:
            raise ValueError("Confirm permanent deletion including child threads")
        method = {
            "archive": "thread/archive",
            "restore": "thread/unarchive",
            "delete": "thread/delete",
        }[action]
        await self.server.call(method, threadId=chat.id)
        if action == "delete":
            await asyncio.to_thread(self.permissions.forget, chat)
            await asyncio.to_thread(self.mcp.forget, chat)
            await asyncio.to_thread(
                self.orchestration.store.forget, chat.workspace, chat.id
            )
        self.events.threads.pop(chat.id, None)
