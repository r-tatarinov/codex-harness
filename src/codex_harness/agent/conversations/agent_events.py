import asyncio
import json
from collections.abc import AsyncGenerator

from codex_harness.agent.account.meter import Meter
from codex_harness.agent.approvals.approvals import Approvals

from .conversation import Conversation
from .streaming_item import OUTPUT_LIMIT, StreamingItem


class AgentEvents:
    TERMINAL = ("disconnected", "stopped")
    DELTAS = (
        "item/agentMessage/delta",
        "item/plan/delta",
        "item/commandExecution/outputDelta",
    )
    REQUESTS = frozenset(
        {
            "item/commandExecution/requestApproval",
            "item/fileChange/requestApproval",
            "item/permissions/requestApproval",
            "item/tool/requestUserInput",
            "mcpServer/elicitation/request",
        }
    )

    def __init__(self, decisions: Approvals) -> None:
        self.decisions = decisions
        self.closed = False
        self.threads: dict[str, Conversation] = {}
        self.listeners: dict[asyncio.Queue, Conversation] = {}

    def receive(self, message: dict) -> None:
        method = message["method"]
        match method:
            case "thread/started":
                return self._registered(message["params"]["thread"])
            case "disconnected":
                return self._disconnect()
            case "account/updated":
                return self.emit("", method, {})
            case "skills/changed":
                return self.emit("", "catalogs/changed", {})
            case "mcpServer/startupStatus/updated" | "mcpServer/oauthLogin/completed":
                return self._mcp_event(message)
            case "account/rateLimits/updated":
                return self._limits(message)
        self._conversation(message, method)

    def _conversation(self, message: dict, method: str) -> None:
        data = message.get("params", {})
        chat = self.owner(data.get("threadId"))
        if not chat:
            return
        if "id" in message:
            self._request(chat, message, data)
        elif data["threadId"] != chat.id and method != "serverRequest/resolved":
            self._agent_event(chat, method, data)
        elif method in self.DELTAS:
            self._delta(chat, method, data)
        elif method in {"item/started", "item/completed"}:
            self._item_event(chat, method, data)
        else:
            self._thread_event(chat, method, data)

    def _agent_event(self, chat: Conversation, method: str, data: dict) -> None:
        running = chat.running
        if not chat.agents.event(method, data):
            return
        if method in {"turn/completed", "thread/closed"}:
            self._clear_requests(chat, data["threadId"])
        if running != chat.running:
            self._workspace_activity(chat)
        self.publish_agents(chat)

    def _registered(self, thread: dict) -> None:
        chat = self.owner(thread.get("parentThreadId"))
        if (
            chat
            and chat.running
            and thread["cwd"] == str(chat.root)
            and chat.agents.register(thread)
        ):
            self.publish_agents(chat)

    def owner(self, key: str | None) -> Conversation | None:
        if not key:
            return None
        if chat := self.threads.get(key):
            return chat
        return next(
            (
                entry
                for entry in self.threads.values()
                if key in entry.agents.turns
                or (entry.turn and key in entry.agents.nodes)
            ),
            None,
        )

    def _request(self, chat: Conversation, message: dict, data: dict) -> None:
        method = message["method"]
        key = str(message["id"])
        can_accept = (
            chat.workspace != "global" or method == "item/tool/requestUserInput"
        )
        choices = self.decisions.options(method, data, can_accept)
        chat.requests[key] = {
            "key": key,
            "id": message["id"],
            "method": method,
            "data": data,
            "canAccept": can_accept,
            "choices": [
                {field: choice[field] for field in ("id", "label", "detail")}
                for choice in choices
            ],
        }
        self.approvals(chat)

    def _mcp_event(self, message: dict) -> None:
        data = message.get("params", {})
        self.emit(data.get("threadId") or "", "catalogs/changed", data)
        chat = self.threads.get(data.get("threadId"))
        if chat and message["method"] == "mcpServer/startupStatus/updated":
            chat.mcp[data["name"]] = {
                key: data.get(key) for key in ("status", "error", "failureReason")
            }

    def _limits(self, message: dict) -> None:
        try:
            meter = Meter.model_validate(message["params"]["rateLimits"])
        except (ValueError, KeyError, TypeError):
            return
        self.emit(
            "", message["method"], {"limits": meter.model_dump(exclude_none=True)}
        )

    def _disconnect(self) -> None:
        for chat in self.threads.values():
            chat.loaded = False
            chat.unloaded.set()
            chat.agents.disconnect()
            chat.turn = ""
            chat.started.set()
            chat.requests.clear()
            chat.streaming.clear()
            chat.parallel = False
        self.emit("", "disconnected", {})

    def _delta(self, chat: Conversation, method: str, data: dict) -> None:
        key = data["itemId"]
        current = chat.streaming.get(key)
        if not current:
            return
        deferred = current.item.get("deferred")
        delta = current.append(data["delta"])
        if delta:
            self.emit(chat.id, method, {"itemId": key, "delta": delta})
        if not deferred and current.item.get("deferred"):
            self.emit(chat.id, "item/started", current.snapshot())

    def _item_event(self, chat: Conversation, method: str, data: dict) -> None:
        if chat.agents.observe(chat.id, data["item"]):
            self.publish_agents(chat)
        item = self.item(data["item"], data["turnId"], defer_output=chat.paginated)
        key = item["id"]
        if method == "item/completed":
            chat.streaming.pop(key, None)
            if item["type"] == "plan":
                chat.proposal = key
                self.emit(chat.id, "state", {"proposal": key})
        elif item["type"] in {"agentMessage", "plan", "commandExecution"}:
            chat.streaming[key] = StreamingItem(item)
        if chat.questions.observe(item):
            self.emit(chat.id, "state", {"questions": chat.questions.pending})
        self.emit(chat.id, method, item)

    def publish_agents(self, chat: Conversation) -> None:
        self.emit(chat.id, "state", chat.agents.view())

    def _thread_event(self, chat: Conversation, method: str, data: dict) -> None:
        match method:
            case "thread/settings/updated":
                chat.configure(data["threadSettings"])
                self.emit(
                    chat.id,
                    "state",
                    {
                        "model": chat.model,
                        "effort": chat.effort,
                        "approval": chat.approval,
                    },
                )
            case "model/rerouted":
                chat.routing = {
                    key: data[key]
                    for key in ("turnId", "fromModel", "toModel", "reason")
                }
                self.emit(chat.id, "state", {"routing": chat.routing})
            case "thread/tokenUsage/updated":
                chat.usage = data["tokenUsage"]
                self.emit(chat.id, "state", {"usage": chat.usage})
            case "turn/diff/updated":
                self.emit(chat.id, method, {})
            case "error":
                self.emit(
                    chat.id,
                    method,
                    data.get("error") or {"message": data.get("message")},
                )
            case "thread/closed":
                chat.loaded = False
                chat.unloaded.set()
            case _:
                self._turn_event(chat, method, data)

    def _turn_event(self, chat: Conversation, method: str, data: dict) -> None:
        match method:
            case "turn/started":
                chat.turn = data["turn"]["id"]
                chat.agents.next_turn()
                chat.orchestration = None
                chat.routing = None
                chat.started.set()
                chat.streaming.clear()
                chat.plan = []
                chat.proposal = ""
                chat.hooks = []
                self._workspace_activity(chat)
                self.emit(
                    chat.id,
                    "state",
                    {
                        "active": chat.turn,
                        "plan": [],
                        "proposal": "",
                        "hooks": [],
                        **chat.agents.view(),
                        "orchestration": None,
                        "routing": None,
                    },
                )
            case "turn/completed":
                if chat.turn == data["turn"]["id"]:
                    chat.turn = ""
                    self._clear_requests(chat, chat.id)
                    chat.streaming.clear()
                    self._workspace_activity(chat)
                    self.emit(chat.id, "state", {"active": ""})
                if data["turn"].get("error"):
                    self.emit(chat.id, "error", data["turn"]["error"])
            case "turn/plan/updated":
                chat.plan = data["plan"]
                self.emit(chat.id, "state", {"plan": chat.plan})
            case "serverRequest/resolved":
                if chat.requests.pop(str(data["requestId"]), None):
                    self.approvals(chat)
            case "hook/started" | "hook/completed":
                self._hook(chat, data["run"])

    def _clear_requests(self, chat: Conversation, thread: str) -> None:
        resolved = [
            key
            for key, request in chat.requests.items()
            if request["data"].get("threadId", chat.id) == thread
        ]
        for key in resolved:
            del chat.requests[key]
        if resolved:
            self.approvals(chat)

    def approvals(self, chat: Conversation) -> None:
        self.emit(chat.id, "state", {"approvals": list(chat.requests.values())})

    def _workspace_activity(self, chat: Conversation) -> None:
        if chat.workspace == "global":
            return
        neighbors = [
            other
            for other in self.threads.values()
            if other.workspace == chat.workspace
        ]
        running = sum(other.running for other in neighbors)
        for other in neighbors:
            parallel = running > other.running
            if other.parallel != parallel:
                other.parallel = parallel
                self.emit(other.id, "state", {"parallel": parallel})

    def _hook(self, chat: Conversation, run: dict) -> None:
        chat.hooks = [h for h in chat.hooks[-39:] if h["id"] != run["id"]]
        chat.hooks.append(
            {
                k: run.get(k)
                for k in (
                    "id",
                    "eventName",
                    "status",
                    "durationMs",
                    "statusMessage",
                    "entries",
                )
            }
        )
        self.emit(chat.id, "state", {"hooks": chat.hooks})

    def item(self, item: dict, turn: str, *, defer_output: bool) -> dict:
        kind = item["type"]
        result = {
            k: item[k]
            for k in (
                "type",
                "id",
                "clientId",
                "text",
                "command",
                "delivery",
                "questions",
                "status",
                "tool",
                "server",
                "exitCode",
                "durationMs",
                "summary",
                "query",
            )
            if k in item
        }
        result["turnId"] = turn
        if kind == "fileChange":
            result["changes"] = [{"path": change["path"]} for change in item["changes"]]
        if kind == "userMessage":
            result["text"] = "\n".join(
                part.get("text", "[" + part["type"] + "]") for part in item["content"]
            )
        if kind == "reasoning":
            result["text"] = "\n".join(result.pop("summary", []))
        if kind in {"commandExecution", "mcpToolCall"}:
            if kind == "mcpToolCall" and item.get("status") == "failed":
                result["failure"] = self._tool_error(item)
            if defer_output and item.get("status") != "inProgress":
                result["deferred"] = bool(
                    item.get("aggregatedOutput")
                    or item.get("result")
                    or item.get("error")
                )
            else:
                result["aggregatedOutput"] = self.output(item)
            result["approvalBlocked"] = (
                "MCP tool call requires approval, but approval policy is never"
                in (result.get("failure", "") + result.get("aggregatedOutput", ""))
            )
        for field in ("text", "aggregatedOutput"):
            value = result.get(field, "")
            if len(value) > OUTPUT_LIMIT and kind != "userMessage":
                result[field] = value[:OUTPUT_LIMIT]
                result["deferred"] = True
        return result

    def _tool_error(self, item: dict) -> str:
        error = item.get("error")
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            return error["message"][:500]
        if isinstance(error, str):
            return error[:500]
        result = item.get("result") or {}
        for block in result.get("content") or []:
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                return block["text"][:500]
        return ""

    def close(self, stopped: bool) -> None:
        self.closed = True
        self.emit("", "stopped" if stopped else "disconnected", {})

    def emit(self, thread: str, method: str, data: dict) -> None:
        if not self.listeners:
            return
        event = self._event(method, data)
        for queue, selected in self.listeners.items():
            if thread and selected.id != thread:
                continue
            if queue.full():
                while not queue.empty():
                    queue.get_nowait()
                if method not in self.TERMINAL:
                    queue.put_nowait(self._sync(selected))
                    continue
            queue.put_nowait(event)

    async def stream(self, chat: Conversation) -> AsyncGenerator[bytes, None]:
        if self.closed:
            return
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue(128)
        self.listeners[queue] = chat
        try:
            queue.put_nowait(self._sync(chat))
            while True:
                try:
                    method, event = await asyncio.wait_for(queue.get(), 10)
                    yield f"data: {event}\n\n".encode()
                    if method in self.TERMINAL:
                        return
                except TimeoutError:
                    yield b": heartbeat\n\n"
        finally:
            del self.listeners[queue]

    def _sync(self, chat: Conversation) -> tuple[str, str]:
        items = [live.snapshot() for live in chat.streaming.values()]
        return self._event("sync", {"items": items})

    @staticmethod
    def _event(method: str, data: dict) -> tuple[str, str]:
        return method, json.dumps({"method": method, "data": data}, ensure_ascii=False)

    @staticmethod
    def output(item: dict) -> str:
        if item["type"] in {"agentMessage", "plan"}:
            return item["text"]
        if item["type"] == "reasoning":
            return "\n".join(item.get("summary", []))
        if item["type"] == "userMessage":
            return "\n".join(part.get("text", "") for part in item["content"])
        if item["type"] == "commandExecution":
            return item.get("aggregatedOutput") or ""
        if item["type"] == "mcpToolCall":
            value = item.get("error") or item.get("result")
            return json.dumps(value, ensure_ascii=False) if value is not None else ""
        return ""
