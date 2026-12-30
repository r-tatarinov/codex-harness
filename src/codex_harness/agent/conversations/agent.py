import asyncio
import base64
from collections.abc import AsyncGenerator, Coroutine
from pathlib import Path

from codex_harness.agent.account.account import Account
from codex_harness.agent.approvals.approvals import Approvals
from codex_harness.agent.configuration.codex_configuration import CodexConfiguration
from codex_harness.agent.history.thread_catalog import ThreadCatalog
from codex_harness.agent.history.thread_sessions import ThreadSessions
from codex_harness.agent.history.turn_history import TurnHistory
from codex_harness.agent.mcp.mcp import Mcp
from codex_harness.agent.memory.memory import Memory
from codex_harness.agent.permissions.access_modes import AccessModes
from codex_harness.agent.permissions.permissions import Permissions
from codex_harness.agent.resources.resources import Resources
from codex_harness.agent.resources.storage import Storage
from codex_harness.agent.review.review import Review
from codex_harness.agent.skills.skills import Skills
from codex_harness.agent.usage.usage import Usage
from codex_harness.checks.file_lock import FileLock
from codex_harness.orchestration.model_choice import ModelChoice
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace

from .agent_events import AgentEvents
from .app_server import AppServer
from .connected_apps import ConnectedApps
from .conversation import Conversation
from .model_catalog import ModelCatalog
from .orchestration import Orchestration
from .workspace_files import WorkspaceFiles


class Agent:
    APPS = ConnectedApps
    FILES = WorkspaceFiles
    ACCESS_MODES = AccessModes
    ACCOUNT = Account
    AGENT_EVENTS = AgentEvents
    APP_SERVER = AppServer
    APPROVALS = Approvals
    CODEX_CONFIGURATION = CodexConfiguration
    THREAD_CATALOG = ThreadCatalog
    TURN_HISTORY = TurnHistory
    SESSIONS = ThreadSessions
    MCP = Mcp
    MEMORY = Memory
    MODEL_CATALOG = ModelCatalog
    ORCHESTRATION = Orchestration
    PERMISSIONS = Permissions
    RESOURCES = Resources
    REVIEW = Review
    SKILLS = Skills
    STORAGE = Storage
    USAGE = Usage

    def __init__(self, space: Workspace, directory: Path) -> None:
        self.server = self.APP_SERVER(self.receive)
        self.approvals = self.APPROVALS(self.server)
        self.events = self.AGENT_EVENTS(self.approvals)
        self.account = self.ACCOUNT(
            self.server, FileLock(directory / "account-reset.lock")
        )
        self.memory = self.MEMORY(self.server)
        self.configuration = self.CODEX_CONFIGURATION(self.server, directory)
        self.permissions = self.PERMISSIONS(
            self.server, directory, configuration=self.configuration
        )
        self.mcp = self.MCP(
            self.server, directory, self.configuration, self.permissions
        )
        self.skills = self.SKILLS(self.server)
        self.apps = self.APPS(self.server)
        self.files = self.FILES(self.server)
        self.threads = self.THREAD_CATALOG(space, self.server, self.events)
        self.turns = self.TURN_HISTORY(self.server, self.events)
        self.catalog = self.MODEL_CATALOG(self.server)
        self.orchestration = self.ORCHESTRATION(self.catalog, directory.parent)
        self.sessions = self.SESSIONS(
            self.threads,
            self.server,
            self.events,
            self.memory,
            self.permissions,
            self.mcp,
            self.orchestration,
        )
        self.access = self.ACCESS_MODES(self.permissions, self.mcp, self.sessions)
        self.usage = self.USAGE(self.threads, self.account)
        self.review = self.REVIEW(self.turns)
        self.storage = self.STORAGE()
        self.resources = self.RESOURCES()

        self.pending: set[asyncio.Task] = set()

    @property
    def busy(self) -> bool:
        return any(chat.busy for chat in tuple(self.events.threads.values()))

    def receive(self, message: dict) -> None:
        method = message["method"]
        if "id" in message and (
            method not in self.events.REQUESTS
            or not self.events.owner(message.get("params", {}).get("threadId"))
        ):
            self.server.send(
                {
                    "id": message["id"],
                    "error": {"code": -32601, "message": "Unsupported client request"},
                }
            )
            return
        if method in {"disconnected", "account/updated"}:
            self.catalog.models.clear()
            self.account.preview = None
            self.usage.account_changed()
        chat = None
        if method in {"turn/started", "turn/completed", "thread/closed"}:
            chat = self.events.owner(message["params"]["threadId"])
        self.events.receive(message)
        if not chat or self.events.closed:
            return
        if method != "turn/started":
            self.release(chat)
        elif message["params"]["threadId"] != chat.id:
            self._schedule(self.turns.refresh_agents(chat))

    async def stream(self, chat: Conversation) -> AsyncGenerator[bytes, None]:
        stream = self.events.stream(chat)
        try:
            async for event in stream:
                yield event
        finally:
            await stream.aclose()
            self.release(chat)

    async def status(self) -> dict:
        status = await self.account.read(details=False)
        await self.catalog.load()
        return {
            "version": self.server.version.split(" ")[0].partition("/")[2],
            "account": status.account.type if status.account else None,
            "plan": status.account.planType if status.account else None,
            "models": [
                entry | {"supportsFast": self.catalog.supports_fast(model)}
                for model, entry in self.catalog.models.items()
            ],
            "modes": self.catalog.modes,
            "limits": status.limits.rateLimits if status.limits else None,
            "memory": await self.server.optional("memory/status"),
        }

    async def defaults(self, project: ProjectContext, workspace: str) -> dict:
        root, _ = await self.scope(project, workspace)
        return await self.catalog.defaults(root)

    async def scope(
        self, project: ProjectContext, workspace: str, thread: str | None = None
    ) -> tuple[Path | None, Conversation | None]:
        if thread:
            chat = await self.thread(project, thread)
            if chat.workspace != workspace:
                raise ValueError("Chat belongs to a different workspace")
            return chat.root, chat
        await self.server.connect()
        if workspace == "global":
            return None, None
        root = await asyncio.to_thread(self.threads.workspace_root, project, workspace)
        return root, None

    def configuration_idle(self, root: Path | None, chat: Conversation | None) -> None:
        if (
            chat is None
            and root is not None
            and any(
                item.root == root and item.busy for item in self.events.threads.values()
            )
        ):
            raise ValueError(
                "Finish active workspace tasks before changing the project configuration"
            )

    async def answer(
        self,
        chat: Conversation,
        item: str,
        turn: str,
        answers: dict[str, str],
        model: str,
        effort: str,
        mode: str,
        manual: bool = False,
        *,
        speed: str | None = None,
    ) -> None:
        if turn != chat.turn or chat.starting:
            raise ValueError("Turn has changed. Review your answer and try again.")
        with chat.questions.reply(item, answers) as text:
            if turn:
                await self.server.call(
                    "turn/steer",
                    threadId=chat.id,
                    expectedTurnId=turn,
                    input=[{"type": "text", "text": text}],
                )
            else:
                await self.start(
                    chat, text, model, effort, mode, [], manual=manual, speed=speed
                )
        self.events.emit(chat.id, "state", {"questions": chat.questions.pending})

    async def command(
        self, project: ProjectContext, thread: str, action: str, instructions: str
    ) -> dict:
        chat = await self.thread(project, thread)
        if chat.busy:
            raise ValueError("Wait for this turn to finish")
        chat.starting = True
        try:
            if action == "fork":
                fork = await self.sessions.fork(project, chat)
                self.release(fork)
                return {"id": fork.id}
            if await self.sessions.resume(chat):
                raise ValueError(
                    "Send a message before running a command with new permissions"
                )
            chat.started.clear()
            if action == "compact":
                await self.server.call("thread/compact/start", threadId=chat.id)
            elif action == "review":
                target = {"type": "uncommittedChanges"}
                if instructions.strip():
                    target = {"type": "custom", "instructions": instructions.strip()}
                await self.server.call(
                    "review/start", threadId=chat.id, target=target, delivery="inline"
                )
            else:
                raise ValueError("Unknown chat command")
            await asyncio.wait_for(chat.started.wait(), 10)
            return {"id": chat.id}
        finally:
            chat.starting = False
            self.release(chat)

    async def start(
        self,
        chat: Conversation,
        text: str,
        model: str,
        effort: str,
        mode: str,
        files: list[tuple[str, str]],
        plan: str | None = None,
        *,
        manual: bool = False,
        speed: str | None = None,
        client_id: str | None = None,
        skills: list[str] | None = None,
        apps: list[str] | None = None,
    ) -> dict:
        if chat.turn or chat.starting:
            raise ValueError("A task is already running in this chat")
        if plan is not None and (plan != chat.proposal or mode != "default"):
            raise ValueError(
                "The proposed plan has changed. Review it before starting."
            )
        chat.starting = True
        try:
            await self.catalog.load()
            route, lead = await self.orchestration.prepare(
                chat, ModelChoice(model, effort), mode, manual
            )
            settings = await self.catalog.settings(
                lead.model, lead.effort, mode, chat.root, speed
            )
            native = self.catalog.current(chat.model or model, chat.effort)
            settings.update(await self.sessions.resume(chat, route))
            content = await self._content(chat, text, files, skills, apps)
            self._add_context(chat, settings, content, route.guidance())
            chat.started.clear()
            chat.routing = None
            before = (chat.model, chat.effort)
            result = await self.server.call(
                "turn/start",
                threadId=chat.id,
                input=content,
                clientUserMessageId=client_id,
                **settings,
            )
            turn = result["turn"]
            if turn["status"] == "inProgress":
                await asyncio.wait_for(chat.started.wait(), 10)
            if (chat.model, chat.effort) == before:
                chat.model, chat.effort = lead.model, lead.effort
            await self.orchestration.remember(chat, route, native, lead, manual)
            chat.orchestration = route.summary(lead, manual)
            self.events.emit(
                chat.id,
                "state",
                {
                    **chat.model_settings(),
                    "routing": chat.routing,
                    "orchestration": chat.orchestration,
                },
            )
            return {"id": turn["id"]}
        finally:
            chat.starting = False
            self.release(chat)

    def _add_context(
        self, chat: Conversation, settings: dict, content: list[dict], guidance: str
    ) -> None:
        notes = self.memory.context(chat)
        if guidance:
            notes["harness_orchestration"] = {"kind": "application", "value": guidance}
        if "plan" in self.catalog.modes:
            settings["additionalContext"] = notes
        elif notes:
            text = "\n".join(note["value"] for note in notes.values())
            content.insert(0, {"type": "text", "text": text})

    def release(self, chat: Conversation) -> None:
        if self.events.closed:
            return
        self._schedule(self._release(chat))

    def _schedule(self, operation: Coroutine) -> None:
        task = asyncio.create_task(operation)
        self.pending.add(task)
        task.add_done_callback(self.pending.discard)

    async def _release(self, chat: Conversation) -> None:
        try:
            await self.sessions.release(chat)
        except (RuntimeError, OSError, TimeoutError) as exc:
            self.events.emit(chat.id, "error", {"message": str(exc)})

    async def steer(
        self,
        chat: Conversation,
        turn: str,
        text: str,
        files: list[tuple[str, str]],
        *,
        client_id: str | None = None,
        skills: list[str] | None = None,
        apps: list[str] | None = None,
    ) -> dict:
        if turn != chat.turn or chat.starting:
            raise ValueError("Turn has changed. Your message has not been sent.")
        content = await self._content(chat, text, files, skills, apps)
        result = await self.server.call(
            "turn/steer",
            threadId=chat.id,
            expectedTurnId=turn,
            input=content,
            clientUserMessageId=client_id,
        )
        return {"id": result["turnId"]}

    async def _content(
        self,
        chat: Conversation,
        text: str,
        files: list[tuple[str, str]],
        skills: list[str] | None,
        apps: list[str] | None,
    ) -> list[dict]:
        content = [{"type": "text", "text": text}]
        for name, value in files:
            if value.startswith(
                (
                    "data:image/png;base64,",
                    "data:image/jpeg;base64,",
                    "data:image/webp;base64,",
                )
            ):
                base64.b64decode(value.partition(",")[2], validate=True)
                content.append({"type": "image", "url": value})
            else:
                content.append(
                    {
                        "type": "text",
                        "text": f"Attached text file {Path(name).name}:\n{value}",
                    }
                )
        await self.skills.attach(chat.root, content, skills or [])
        await self.apps.attach(chat.id, content, apps or [])
        return content

    async def stop(self, chat: Conversation) -> None:
        if not chat.running:
            raise ValueError("No active turn")
        children = chat.agents.turns.copy()
        if chat.turn:
            await self.server.call("turn/interrupt", threadId=chat.id, turnId=chat.turn)
        for key, turn in children.items():
            if chat.agents.turns.get(key) == turn:
                await self.server.call("turn/interrupt", threadId=key, turnId=turn)

    async def close(self) -> None:
        self.events.closed = True
        for task in tuple(self.pending):
            task.cancel()
        await asyncio.gather(*self.pending, return_exceptions=True)
        await self.server.close()

    async def metrics(
        self, project: ProjectContext, thread: str | None, workspace: str | None
    ) -> dict:
        root = project.root
        scope = project.ref.id
        if thread:
            chat = await self.thread(project, thread)
            chats = [chat]
            root, scope = chat.root, chat.id
        else:
            if workspace:
                root = await asyncio.to_thread(
                    self.threads.workspace_root, project, workspace
                )
                scope = workspace
            chats = [
                c
                for c in self.events.threads.values()
                if scope == "global" or c.workspace == scope
            ]
        terminals = {}
        for chat in chats:
            if chat.loaded and (thread or chat.running):
                data = await self.server.optional(
                    "thread/backgroundTerminals/list", threadId=chat.id
                )
                terminals.update(
                    {
                        t["osPid"]: chat.id
                        for t in data.get("data", [])
                        if t.get("osPid")
                    }
                )
        process = self.server.process
        pid = process.pid if process and process.returncode is None else None
        return await asyncio.to_thread(
            self.resources.measure, scope, root, pid, terminals, chats, self.server.home
        )

    async def thread(self, project: ProjectContext, key: str) -> Conversation:
        await self.server.connect()
        return await self.sessions.resolve(project, key)

    async def goal(
        self, chat: Conversation, objective: str, budget: int | None
    ) -> dict:
        if not objective:
            return await self.server.call("thread/goal/clear", threadId=chat.id)
        if chat.busy:
            raise ValueError("A task is already running in this chat")
        chat.starting = True
        try:
            await self.sessions.resume(chat)
            return await self.server.call(
                "thread/goal/set",
                threadId=chat.id,
                objective=objective,
                status="active",
                tokenBudget=budget,
            )
        finally:
            chat.starting = False
