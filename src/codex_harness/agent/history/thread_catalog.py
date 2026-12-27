import asyncio
import tempfile
from pathlib import Path

from codex_harness.agent.conversations.agent_events import AgentEvents
from codex_harness.agent.conversations.agent_tree import AgentTree
from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.usage.usage_thread import UsageThread
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace


class ThreadCatalog:
    TREE = AgentTree
    GENERAL = HARNESS_ROOT / "chats"
    SOURCES = ("cli", "vscode", "appServer", "exec", "unknown")

    def __init__(
        self, space: Workspace, server: AppServer, events: AgentEvents
    ) -> None:
        self.space = space
        self.server = server
        self.events = events

    async def list_threads(
        self, project: ProjectContext, archived: bool, search: str, cursor: str | None
    ) -> dict:
        roots = await asyncio.to_thread(self.roots, project)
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
                workspace = self.owner(root, roots, project)
                if workspace:
                    entries.append(self._entry(thread, workspace))
            cursor = page.get("nextCursor")
            if entries or not cursor:
                break
        return {"threads": entries, "cursor": cursor}

    async def usage_threads(
        self,
        project: ProjectContext,
        current_account: bool,
        ancestor: str | None = None,
    ) -> dict[str, UsageThread]:
        roots = await asyncio.to_thread(self.roots, project)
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
                    ancestorThreadId=ancestor,
                    useStateDbOnly=True,
                    modelProviders=[],
                    sourceKinds=[*self.SOURCES, "subAgent", "subAgentThreadSpawn"],
                )
                for item in page["data"]:
                    thread = self._usage_thread(item, roots, project, archived)
                    if thread:
                        threads[thread.id] = thread
                cursor = page.get("nextCursor")
                if not cursor:
                    break
        return threads

    def _usage_thread(
        self,
        item: dict,
        roots: dict[Path, str],
        project: ProjectContext,
        archived: bool,
    ) -> UsageThread | None:
        root = Path(item["cwd"])
        owner = self.owner(root, roots, project)
        if not owner or not item.get("path"):
            return None
        source = item.get("source")
        parent = item.get("parentThreadId")
        if isinstance(source, dict) and "subAgent" in source and not parent:
            return None
        return UsageThread(
            item["id"],
            owner,
            root,
            Path(item["path"]),
            (item.get("name") or "")[:160],
            archived,
            parent,
            bool(item.get("forkedFromId")),
            self.TREE.role(item) if parent else "",
        )

    def _entry(self, thread: dict, workspace: str) -> dict:
        chat = self.events.threads.get(thread["id"])
        return {
            "id": thread["id"],
            "workspace": workspace,
            "title": thread.get("name") or thread.get("preview", "")[:160],
            "updated": thread["updatedAt"],
            "active": bool(chat and chat.running),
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

    def new_root(self, project: ProjectContext, workspace: str) -> Path:
        root = self.workspace_root(project, workspace)
        if workspace == "global":
            self.GENERAL.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.GENERAL.resolve() != self.GENERAL:
                raise ValueError("Invalid general chat root")
            root = Path(tempfile.mkdtemp(prefix="general-", dir=self.GENERAL))
        if root.resolve() != root or not root.is_dir():
            raise ValueError("Select an available workspace")
        return root

    def workspace_root(self, project: ProjectContext, key: str) -> Path:
        if key == project.ref.id:
            return project.root
        if project.global_scope:
            entry = next(
                (item for item in self.space.projects() if item.id == key), None
            )
            if entry:
                return Path(entry.root)
        raise ValueError("Select an available workspace")

    def roots(self, project: ProjectContext) -> dict[Path, str]:
        roots = {Path(p.root): p.id for p in self.space.projects()}
        if not project.global_scope:
            roots[project.root] = project.ref.id
        return roots

    def owner(
        self, root: Path, roots: dict[Path, str], project: ProjectContext
    ) -> str | None:
        if not root.is_absolute() or ".." in root.parts:
            return None
        if root.parent == self.GENERAL and root.name.startswith("general-"):
            return "global" if project.global_scope else None
        owner = next((roots[p] for p in (root, *root.parents) if p in roots), None)
        return owner if project.global_scope or owner == project.ref.id else None
