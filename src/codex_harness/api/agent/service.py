import asyncio
import base64
from collections.abc import AsyncGenerator
from pathlib import Path

from ...checks.locking import FileLock
from ..context import ProjectContext
from ..workspace import Workspace
from .access import AccessModes
from .account import Account
from .account_schema import Meter
from .approvals import Approvals
from .codex_configuration import CodexConfiguration
from .events import AgentEvents
from .history import History
from .mcp import Mcp
from .memory import Memory
from .permissions import Permissions
from .protocol import AppServer
from .resources import Resources
from .review import Review
from .schema import Conversation
from .skills import Skills
from .storage import Storage
from .usage import Usage


class Agent:
    def __init__(self, space: Workspace, directory: Path) -> None:
        self.server = AppServer(self.receive)
        self.approvals = Approvals(self.server)
        self.events = AgentEvents(self.approvals)
        self.account = Account(self.server, FileLock(directory / "account-reset.lock"))
        self.memory = Memory(self.server)
        self.configuration = CodexConfiguration(self.server, directory)
        self.permissions = Permissions(
            self.server, directory, configuration=self.configuration
        )
        self.mcp = Mcp(self.server, directory, self.configuration, self.permissions)
        self.skills = Skills(self.server)
        self.history = History(
            space, self.server, self.events, self.memory, self.permissions, self.mcp
        )
        self.access = AccessModes(self.permissions, self.mcp, self.history)
        self.usage = Usage(self.history, self.account)
        self.review = Review(self.history)
        self.storage = Storage()
        self.resources = Resources()

        self.models: dict[str, dict] = {}
        self.modes: list[str] = []
        self.releasing: set[asyncio.Task] = set()

    @property
    def busy(self) -> bool:
        return any(t.turn or t.starting for t in tuple(self.events.threads.values()))

    def receive(self, message: dict) -> None:
        method = message["method"]
        if "id" in message and (
            method not in self.events.REQUESTS
            or message.get("params", {}).get("threadId") not in self.events.threads
        ):
            self.server.send(
                {
                    "id": message["id"],
                    "error": {"code": -32601, "message": "Unsupported client request"},
                }
            )
            return
        if method in {"disconnected", "account/updated"}:
            self.models.clear()
            self.account.preview = None
            self.usage.account_changed()
        if method == "account/updated":
            self.events.emit("", method, {})
            return
        if method == "skills/changed":
            self.events.emit("", "catalogs/changed", {})
            return
        if method in {
            "mcpServer/startupStatus/updated",
            "mcpServer/oauthLogin/completed",
        }:
            self._mcp_event(message)
            return
        if method == "account/rateLimits/updated":
            try:
                meter = Meter.model_validate(message["params"]["rateLimits"])
            except (ValueError, KeyError, TypeError):
                return
            self.events.emit(
                "", method, {"limits": meter.model_dump(exclude_none=True)}
            )
            return
        self.events.receive(message)
        if method == "turn/completed":
            chat = self.events.threads.get(message["params"]["threadId"])
            if chat is not None:
                self.release(chat)

    def _mcp_event(self, message: dict) -> None:
        data = message.get("params", {})
        self.events.emit(data.get("threadId") or "", "catalogs/changed", data)
        chat = self.events.threads.get(data.get("threadId"))
        if chat and message["method"] == "mcpServer/startupStatus/updated":
            chat.mcp[data["name"]] = {
                key: data.get(key) for key in ("status", "error", "failureReason")
            }

    async def stream(self, chat: Conversation) -> AsyncGenerator[bytes, None]:
        stream = self.events.stream(chat)
        try:
            async for event in stream:
                yield event
        finally:
            await stream.aclose()
            self.release(chat)

    def release(self, chat: Conversation) -> None:
        if self.events.closed:
            return
        task = asyncio.create_task(self._release(chat))
        self.releasing.add(task)
        task.add_done_callback(self.releasing.discard)

    async def _release(self, chat: Conversation) -> None:
        try:
            await self.history.release(chat)
        except (RuntimeError, OSError, TimeoutError) as exc:
            self.events.emit(chat.id, "error", {"message": str(exc)})

    async def status(self) -> dict:
        status = await self.account.read(details=False)
        await self._load_models()
        return {
            "version": self.server.version.split(" ")[0].partition("/")[2],
            "account": status.account.type if status.account else None,
            "plan": status.account.planType if status.account else None,
            "models": list(self.models.values()),
            "modes": self.modes,
            "limits": status.limits.rateLimits if status.limits else None,
            "memory": await self.optional("memory/status"),
        }

    async def _load_models(self) -> None:
        if self.models:
            return
        models = await self.server.call("model/list")
        modes = await self.optional("collaborationMode/list")
        self.models = {m["model"]: m for m in models["data"] if not m.get("hidden")}
        self.modes = [
            m["mode"] for m in modes.get("data", []) if m["mode"] in ("default", "plan")
        ]

    async def defaults(self, project: ProjectContext, workspace: str) -> dict:
        root, _ = await self.scope(project, workspace)
        await self._load_models()
        result = await self.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=False
        )
        config = result["config"]
        model = config.get("model")
        if not model:
            model = next(
                (item["model"] for item in self.models.values() if item["isDefault"]),
                "",
            )
        available = self.models.get(model, {})
        return {
            "model": model,
            "effort": config.get("model_reasoning_effort")
            or available.get("defaultReasoningEffort", ""),
        }

    async def optional(self, method: str, **params: object) -> dict:
        try:
            return await self.server.call(method, **params)
        except RuntimeError:
            return {}

    async def thread(self, project: ProjectContext, key: str) -> Conversation:
        await self.server.connect()
        return await self.history.resolve(project, key)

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
        root = await asyncio.to_thread(self.history.workspace_root, project, workspace)
        return root, None

    def configuration_idle(self, root: Path | None, chat: Conversation | None) -> None:
        if (
            chat is None
            and root is not None
            and any(
                item.root == root and (item.turn or item.starting)
                for item in self.events.threads.values()
            )
        ):
            raise ValueError(
                "Finish active workspace tasks before changing the project configuration"
            )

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
        client_id: str | None = None,
        skills: list[str] | None = None,
    ) -> dict:
        if chat.turn or chat.starting:
            raise ValueError("A task is already running in this chat")
        if plan is not None and (plan != chat.proposal or mode != "default"):
            raise ValueError(
                "The proposed plan has changed. Review it before starting."
            )
        chat.starting = True
        try:
            await self._load_models()
            settings = self._settings(model, effort, mode)
            content = self._content(text, files)
            await self.skills.attach(chat.root, content, skills or [])
            settings.update(await self.history.resume(chat))
            notes = self.memory.context(chat)
            if "plan" in self.modes:
                settings["additionalContext"] = notes
            elif notes:
                content.insert(
                    0,
                    {
                        "type": "text",
                        "text": "\n".join(n["value"] for n in notes.values()),
                    },
                )
            chat.started.clear()
            chat.routing = None
            result = await self.server.call(
                "turn/start",
                threadId=chat.id,
                input=content,
                clientUserMessageId=client_id,
                **settings,
            )
            turn = result["turn"]
            chat.model, chat.effort = model, effort
            if turn["status"] == "inProgress":
                await asyncio.wait_for(chat.started.wait(), 10)
            return {"id": turn["id"]}
        finally:
            chat.starting = False
            self.release(chat)

    async def answer(
        self,
        chat: Conversation,
        item: str,
        turn: str,
        answers: dict[str, str],
        model: str,
        effort: str,
        mode: str,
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
                await self.start(chat, text, model, effort, mode, [])
        self.events.emit(chat.id, "state", {"questions": chat.questions.pending})

    async def steer(
        self,
        chat: Conversation,
        turn: str,
        text: str,
        files: list[tuple[str, str]],
        *,
        client_id: str | None = None,
        skills: list[str] | None = None,
    ) -> dict:
        if turn != chat.turn or chat.starting:
            raise ValueError("Turn has changed. Your message has not been sent.")
        content = self._content(text, files)
        await self.skills.attach(chat.root, content, skills or [])
        result = await self.server.call(
            "turn/steer",
            threadId=chat.id,
            expectedTurnId=turn,
            input=content,
            clientUserMessageId=client_id,
        )
        return {"id": result["turnId"]}

    def _settings(self, model: str, effort: str, mode: str) -> dict:
        if model not in self.models:
            raise ValueError("Select an available model")
        levels = self.models[model]["supportedReasoningEfforts"]
        if effort and not any(level["reasoningEffort"] == effort for level in levels):
            raise ValueError("Unsupported reasoning effort")
        if mode in self.modes:
            return {
                "collaborationMode": {
                    "mode": mode,
                    "settings": {
                        "model": model,
                        "reasoning_effort": effort or None,
                        "developer_instructions": None,
                    },
                }
            }
        if mode != "default":
            raise ValueError("Mode unavailable")
        return {"model": model, "effort": effort or None}

    def _content(self, text: str, files: list[tuple[str, str]]) -> list[dict]:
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
        return content

    async def stop(self, chat: Conversation) -> None:
        if not chat.turn:
            raise ValueError("No active turn")
        await self.server.call("turn/interrupt", threadId=chat.id, turnId=chat.turn)

    async def close(self) -> None:
        self.events.closed = True
        for task in tuple(self.releasing):
            task.cancel()
        await asyncio.gather(*self.releasing, return_exceptions=True)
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
                    self.history.workspace_root, project, workspace
                )
                scope = workspace
            chats = [
                c
                for c in self.events.threads.values()
                if scope == "global" or c.workspace == scope
            ]
        terminals = {}
        for chat in chats:
            if chat.loaded and (thread or chat.turn):
                data = await self.optional(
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

    async def goal(
        self, chat: Conversation, objective: str, budget: int | None
    ) -> dict:
        if not objective:
            return await self.server.call("thread/goal/clear", threadId=chat.id)
        if chat.turn or chat.starting:
            raise ValueError("A task is already running in this chat")
        chat.starting = True
        try:
            await self.history.resume(chat)
            return await self.server.call(
                "thread/goal/set",
                threadId=chat.id,
                objective=objective,
                status="active",
                tokenBudget=budget,
            )
        finally:
            chat.starting = False
