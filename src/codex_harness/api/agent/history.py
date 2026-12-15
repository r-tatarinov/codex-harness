import asyncio
import tempfile
from pathlib import Path

from ...checks.config import HARNESS_ROOT
from ..context import ProjectContext
from ..workspace import Workspace
from .events import AgentEvents
from .memory import Memory
from .protocol import AppServer
from .schema import Conversation
from .usage_schema import UsageThread


class History:
    GENERAL = HARNESS_ROOT / "chats"
    SOURCES = ("cli", "vscode", "appServer", "exec", "unknown")

    def __init__(
        self, space: Workspace, server: AppServer, events: AgentEvents, memory: Memory
    ) -> None:
        self.space = space
        self.server = server
        self.events = events
        self.memory = memory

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
            "waiting": bool(chat and chat.requests),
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

    async def create(self, project: ProjectContext, workspace: str) -> Conversation:
        root = await asyncio.to_thread(self.workspace_root, project, workspace)
        if workspace == "global":
            self.GENERAL.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.GENERAL.resolve() != self.GENERAL:
                raise ValueError("Invalid general chat root")
            root = Path(tempfile.mkdtemp(prefix="general-", dir=self.GENERAL))
        if root.resolve() != root or not root.is_dir():
            raise ValueError("Select an available workspace")
        enabled = workspace != "global" and self.memory.workspace(workspace)
        started = await self.server.call(
            "thread/start", cwd=str(root), **await self.options(workspace, enabled)
        )
        if Path(started["cwd"]) != root:
            raise ValueError("Unexpected Codex working directory")
        chat = self._register(started["thread"], workspace)
        chat.loaded = True
        chat.memory = enabled
        return chat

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
        chat = Conversation(raw["id"], Path(raw["cwd"]), owner)
        if raw.get("path"):
            chat.rollout = Path(raw["path"])
        return self.events.threads.setdefault(chat.id, chat)

    async def turns(self, chat: Conversation, cursor: str | None = None) -> dict:
        records, next_cursor = await self.page(chat, cursor)
        turns = [
            {
                "id": turn["id"],
                "status": turn["status"],
                "error": (turn.get("error") or {}).get("message"),
                "items": [self.events.item(item) for item in turn["items"]],
            }
            for turn in reversed(records)
        ]
        return {"turns": turns, "cursor": next_cursor}

    async def page(
        self, chat: Conversation, cursor: str | None, *, limit: int = 20
    ) -> tuple[list[dict], str | None]:
        if (
            chat.loaded
            and not chat.turn
            and (not chat.rollout or not chat.rollout.exists())
        ):
            return [], None
        page = await self.server.call(
            "thread/turns/list",
            threadId=chat.id,
            limit=limit,
            itemsView="full",
            cursor=cursor,
            sortDirection="desc",
        )
        return page["data"], page.get("nextCursor")

    async def resume(self, chat: Conversation) -> None:
        enabled = self.memory.enabled(chat)
        if chat.loaded and chat.memory == enabled:
            return
        if chat.loaded and (not chat.rollout or not chat.rollout.is_file()):
            await self.memory.set_mode(chat, enabled)
            return
        response = await self.server.call(
            "thread/resume",
            threadId=chat.id,
            excludeTurns=True,
            **await self.options(chat.workspace, enabled),
        )
        if Path(response["cwd"]) != chat.root:
            raise ValueError("Thread root changed")
        if chat.workspace != "global" and (enabled or chat.memory):
            await self.memory.set_mode(chat, enabled)
        chat.loaded = True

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
        self.events.threads.pop(chat.id, None)
