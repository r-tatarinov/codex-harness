import asyncio
import base64
import json
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from ...checks.config import HARNESS_ROOT
from ..context import ProjectContext
from ..workspace import Workspace
from .events import AgentEvents
from .mcp import Mcp
from .mcp_schema import McpOverride
from .memory import Memory
from .permission_schema import ACCESS_MODES, AccessMode, PermissionValues
from .permissions import Permissions
from .protocol import AppServer
from .schema import OUTPUT_LIMIT, Conversation
from .usage_schema import UsageThread


class History:
    GENERAL = HARNESS_ROOT / "chats"
    PAGE_SIZE = 20
    SOURCES = ("cli", "vscode", "appServer", "exec", "unknown")

    def __init__(
        self,
        space: Workspace,
        server: AppServer,
        events: AgentEvents,
        memory: Memory,
        permissions: Permissions,
        mcp: Mcp,
    ) -> None:
        self.space = space
        self.server = server
        self.events = events
        self.memory = memory
        self.permissions = permissions
        self.mcp = mcp

    def workspace_root(self, project: ProjectContext, key: str) -> Path:
        if key == project.ref.id:
            return project.root
        if project.global_scope:
            for entry in self.space.projects():
                if entry.id == key:
                    return Path(entry.root)
        raise ValueError("Select an available workspace")

    def _roots(self, project: ProjectContext) -> dict[Path, str]:
        roots = {Path(p.root): p.id for p in self.space.projects()}
        if not project.global_scope:
            roots[project.root] = project.ref.id
        return roots

    def _owner(
        self, root: Path, roots: dict[Path, str], project: ProjectContext
    ) -> str | None:
        if not root.is_absolute() or ".." in root.parts:
            return None
        if root.parent == self.GENERAL and root.name.startswith("general-"):
            return "global" if project.global_scope else None
        owner = next((roots[p] for p in (root, *root.parents) if p in roots), None)
        return owner if project.global_scope or owner == project.ref.id else None

    async def list_threads(
        self, project: ProjectContext, archived: bool, search: str, cursor: str | None
    ) -> dict:
        roots = await asyncio.to_thread(self._roots, project)
        entries = []
        for _ in range(8):
            page = await self.server.call(
                "thread/list",
                limit=60,
                cursor=cursor,
                archived=archived,
                searchTerm=search or None,
                useStateDbOnly=True,
                sortKey="updated_at",
                sourceKinds=self.SOURCES,
            )
            for thread in page["data"]:
                root = Path(thread["cwd"])
                workspace = self._owner(root, roots, project)
                if workspace:
                    entries.append(self._entry(thread, workspace))
            cursor = page.get("nextCursor")
            if entries or not cursor:
                break
        return {"threads": entries, "cursor": cursor}

    async def usage_threads(
        self, project: ProjectContext, current_account: bool
    ) -> dict[str, UsageThread]:
        roots = await asyncio.to_thread(self._roots, project)
        threads: dict[str, UsageThread] = {}
        for archived in (False, True):
            cursor = None
            while True:
                page = await self.server.call(
                    "thread/list",
                    limit=100,
                    archived=archived,
                    cursor=cursor,
                    currentAccountOnly=current_account,
                    useStateDbOnly=True,
                    modelProviders=[],
                    sourceKinds=[*self.SOURCES, "subAgent", "subAgentThreadSpawn"],
                )
                for item in page["data"]:
                    root = Path(item["cwd"])
                    owner = self._owner(root, roots, project)
                    if not owner or not item.get("path"):
                        continue
                    source = item.get("source")
                    parent = item.get("parentThreadId")
                    if isinstance(source, dict) and "subAgent" in source and not parent:
                        continue
                    thread = item["id"]
                    threads[thread] = UsageThread(
                        thread,
                        owner,
                        root,
                        Path(item["path"]),
                        (item.get("name") or "")[:160],
                        archived,
                        parent,
                        bool(item.get("forkedFromId")),
                    )
                cursor = page.get("nextCursor")
                if not cursor:
                    break
        return threads

    def _entry(self, thread: dict, workspace: str) -> dict:
        chat = self.events.threads.get(thread["id"])
        return {
            "id": thread["id"],
            "workspace": workspace,
            "title": thread.get("name") or thread.get("preview", "")[:160],
            "updated": thread["updatedAt"],
            "active": bool(chat and chat.turn),
            "waiting": bool(chat and (chat.requests or chat.questions.pending)),
        }

    async def hooks(self, project: ProjectContext, workspace: str) -> dict:
        if workspace == "global":
            raise ValueError("Select a project to inspect hooks")
        root = await asyncio.to_thread(self.workspace_root, project, workspace)
        result = await self.server.call("hooks/list", cwds=[str(root)])
        return {
            "review": any(
                not hook["enabled"]
                or hook.get("trustStatus") in {"untrusted", "modified"}
                for group in result["data"]
                for hook in group["hooks"]
                if "codex-harness-" in (hook.get("command") or "")
            )
        }

    async def create(
        self,
        project: ProjectContext,
        workspace: str,
        mcp: list[McpOverride] | None = None,
        access: AccessMode | None = None,
        confirmed: bool = False,
    ) -> Conversation:
        if access is not None and not confirmed:
            raise ValueError("Confirm the selected access mode")
        root = await asyncio.to_thread(self.workspace_root, project, workspace)
        if workspace == "global":
            self.GENERAL.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.GENERAL.resolve() != self.GENERAL:
                raise ValueError("Invalid general chat root")
            root = Path(tempfile.mkdtemp(prefix="general-", dir=self.GENERAL))
        if root.resolve() != root or not root.is_dir():
            raise ValueError("Select an available workspace")
        enabled = workspace != "global" and self.memory.workspace(workspace)
        options = await self.options(workspace, enabled)
        if mcp:
            options["config"].update(await self.mcp.initial(root, mcp))
        started, selected = await self._start(
            root, workspace, options, mcp or [], access
        )
        if Path(started["cwd"]) != root:
            raise ValueError("Unexpected Codex working directory")
        chat = self._register(started["thread"], workspace)
        chat.configure(started)
        chat.loaded = True
        chat.memory = enabled
        values = ACCESS_MODES[access] if access not in (None, "inherit") else None
        await self._save_initial(chat, values, selected)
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
    ) -> None:
        try:
            if values is not None:
                await asyncio.to_thread(self.permissions.save_initial, chat, values)
            if selected:
                await asyncio.to_thread(self.mcp.save_initial, chat, selected)
        except (OSError, ValueError):
            await self._unsubscribe(chat)
            await asyncio.to_thread(self.permissions.forget, chat)
            await asyncio.to_thread(self.mcp.forget, chat)
            self.events.threads.pop(chat.id, None)
            raise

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

    async def resolve(self, project: ProjectContext, thread: str) -> Conversation:
        chat = self.events.threads.get(thread)
        roots = await asyncio.to_thread(self._roots, project)
        if chat is None:
            result = await self.server.call(
                "thread/read", threadId=thread, includeTurns=False
            )
            raw = result["thread"]
            owner = self._owner(Path(raw["cwd"]), roots, project)
            if not owner or raw["id"] != thread:
                raise ValueError("Thread outside this workspace")
            chat = self._register(raw, owner)
        elif self._owner(chat.root, roots, project) != chat.workspace:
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

    async def refresh_settings(self, chat: Conversation) -> None:
        if chat.loaded and not chat.rollout and not chat.started.is_set():
            return
        response = await self.server.call(
            "thread/read", threadId=chat.id, includeTurns=False
        )
        chat.configure(response["thread"])
        if response["thread"].get("path"):
            chat.rollout = Path(response["thread"]["path"])

    async def turns(
        self, chat: Conversation, cursor: str | None = None, direction: str = "desc"
    ) -> dict:
        records, next_cursor, backwards = await self.page(
            chat, cursor, direction=direction
        )
        if chat.paginated and records and not cursor and not chat.turn:
            latest = await self._latest(chat)
            if latest and latest["id"] == records[-1]["id"] and latest.get("error"):
                records[-1]["error"] = latest["error"]["message"]
        for turn in records:
            items = [
                self.events.item(item, turn["id"], defer_output=chat.paginated)
                for item in turn["items"]
            ]
            for item in items:
                if chat.questions.observe(item):
                    self.events.emit(
                        chat.id, "state", {"questions": chat.questions.pending}
                    )
            turn["items"] = items
        if not cursor and not chat.turn:
            chat.proposal = next(
                (
                    item["id"]
                    for turn in records[-1:]
                    for item in reversed(turn["items"])
                    if item["type"] == "plan"
                ),
                "",
            )
        return {"turns": records, "cursor": next_cursor, "backwards": backwards}

    async def page(
        self,
        chat: Conversation,
        cursor: str | None,
        *,
        review: str = "",
        turn: str | None = None,
        direction: str = "desc",
    ) -> tuple[list[dict], str | None, str | None]:
        if (
            chat.loaded
            and not chat.turn
            and (not chat.rollout or not chat.rollout.exists())
        ):
            return [], None, None
        if chat.paginated:
            if review == "turn" and not turn:
                latest = await self._latest(chat)
                if not latest:
                    return [], None, None
                turn = latest["id"]
            return await self._items(chat, cursor, turn, direction)
        records, next_cursor, backwards = await self._legacy_page(
            chat, cursor, direction, bool(review)
        )
        if review == "turn":
            return records, None, None
        return records, next_cursor, backwards

    async def _legacy_page(
        self, chat: Conversation, cursor: str | None, direction: str, full: bool
    ) -> tuple[list[dict], str | None, str | None]:
        cursor, offset, native_direction = self._legacy_position(cursor, direction)
        page = await self.server.call(
            "thread/turns/list",
            threadId=chat.id,
            limit=1,
            itemsView="full",
            cursor=cursor,
            sortDirection=native_direction,
        )
        records = [
            {
                "id": entry["id"],
                "status": entry["status"],
                "error": (entry.get("error") or {}).get("message"),
                "items": entry["items"],
            }
            for entry in page["data"]
        ]
        if full or not records:
            return records, page.get("nextCursor"), page.get("backwardsCursor")
        return self._legacy_window(
            records, page, cursor, offset, direction, native_direction
        )

    def _legacy_position(
        self, cursor: str | None, direction: str
    ) -> tuple[str | None, int | None, str]:
        if not cursor or not cursor.startswith("harness:"):
            return cursor, None, direction
        cursor, offset, native_direction = json.loads(
            base64.urlsafe_b64decode(cursor[8:])
        )
        if (
            (cursor is not None and not isinstance(cursor, str))
            or type(offset) is not int
            or offset < 0
            or native_direction not in ("asc", "desc")
        ):
            raise ValueError("Invalid history cursor")
        return cursor, offset, native_direction

    def _legacy_window(
        self,
        records: list[dict],
        page: dict,
        cursor: str | None,
        offset: int | None,
        direction: str,
        native_direction: str,
    ) -> tuple[list[dict], str | None, str | None]:
        items = records[0]["items"]
        if offset is None:
            offset = len(items) if direction == "desc" else 0
        start = max(0, offset - self.PAGE_SIZE) if direction == "desc" else offset
        end = offset if direction == "desc" else offset + self.PAGE_SIZE
        records[0]["items"] = items[start:end]
        older = page.get("nextCursor")
        newer = page.get("backwardsCursor")
        if native_direction == "asc":
            older, newer = newer, older
        if page.get("backwardsCursor"):
            cursor = page["backwardsCursor"]
            native_direction = "asc" if native_direction == "desc" else "desc"
        if start:
            older = self._legacy_cursor(cursor, start, native_direction)
        if end < len(items):
            newer = self._legacy_cursor(cursor, end, native_direction)
        if direction == "asc":
            return records, newer, older
        return records, older, newer

    def _legacy_cursor(self, cursor: str | None, offset: int, direction: str) -> str:
        position = json.dumps([cursor, offset, direction]).encode()
        return "harness:" + base64.urlsafe_b64encode(position).decode()

    async def _latest(self, chat: Conversation) -> dict | None:
        page = await self.server.call(
            "thread/turns/list",
            threadId=chat.id,
            limit=1,
            itemsView="notLoaded",
            sortDirection="desc",
        )
        return next(iter(page["data"]), None)

    async def _items(
        self, chat: Conversation, cursor: str | None, turn: str | None, direction: str
    ) -> tuple[list[dict], str | None, str | None]:
        defer = {"commandExecution": True, "mcpToolCall": True}
        page = await self.server.call(
            "thread/items/list",
            threadId=chat.id,
            turnId=turn,
            limit=self.PAGE_SIZE,
            cursor=cursor,
            sortDirection=direction,
            deferOutput=defer if turn else None,
        )
        records: dict[str, dict] = {}
        ordered = reversed(page["data"]) if direction == "desc" else page["data"]
        for entry in ordered:
            key = entry["turnId"]
            if key not in records:
                records[key] = {"id": key, "items": []}
            records[key]["items"].append(entry["item"])
        return (
            list(records.values()),
            page.get("nextCursor"),
            page.get("backwardsCursor"),
        )

    async def output(
        self, chat: Conversation, turn: str, item: str, number: int
    ) -> dict:
        page = await self.server.call(
            "thread/items/read", threadId=chat.id, turnId=turn, itemIds=[item]
        )
        for entry in page["data"]:
            if entry["turnId"] == turn and entry["item"]["id"] == item:
                output = self.events.output(entry["item"])
                offset = number * OUTPUT_LIMIT
                end = offset + OUTPUT_LIMIT
                return {"text": output[offset:end], "more": end < len(output)}
        raise ValueError("Output unavailable")

    @asynccontextmanager
    async def connection(self, chat: Conversation | None) -> AsyncIterator[None]:
        if chat is not None and not chat.loaded:
            await self.resume(chat)
        try:
            yield
        finally:
            if chat is not None:
                await self.release(chat)

    async def resume(self, chat: Conversation) -> dict:
        async with chat.lifecycle:
            return await self._resume(chat)

    async def release(self, chat: Conversation) -> None:
        async with chat.lifecycle:
            if chat.turn or chat.starting or chat in self.events.listeners.values():
                return
            if chat.loaded and chat.started.is_set() and not chat.rollout:
                await self.refresh_settings(chat)
                if chat.turn or chat.starting or chat in self.events.listeners.values():
                    return
            if chat.loaded and chat.rollout and chat.rollout.is_file():
                await self._unsubscribe(chat)

    async def _unsubscribe(self, chat: Conversation) -> None:
        chat.unloaded.clear()
        result = await self.server.call("thread/unsubscribe", threadId=chat.id)
        if result.get("status") in {"notLoaded", "notSubscribed"}:
            chat.loaded = False
            return
        await asyncio.wait_for(chat.unloaded.wait(), 10)

    async def _resume(self, chat: Conversation) -> dict:
        enabled = self.memory.enabled(chat)
        permissions = await self.permissions.runtime(chat)
        mcp, mcp_revision = await asyncio.to_thread(self.mcp.overrides, chat)
        if (
            chat.loaded
            and chat.memory == enabled
            and chat.permission_revision == permissions.revision
            and chat.mcp_revision == mcp_revision
        ):
            return {}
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
        chat.permission_revision = permissions.revision
        chat.mcp_revision = mcp_revision
        chat.configure(response)
        return {}

    async def manage(
        self, chat: Conversation, action: str, title: str, confirmed: bool
    ) -> None:
        if chat.turn or chat.starting:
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
        self.events.threads.pop(chat.id, None)
