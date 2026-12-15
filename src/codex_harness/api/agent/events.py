import asyncio
import json
from collections.abc import AsyncIterator

from .schema import Conversation


class AgentEvents:
    METHODS = frozenset(
        {
            "item/agentMessage/delta",
            "item/plan/delta",
            "item/commandExecution/outputDelta",
            "item/mcpToolCall/progress",
            "item/started",
            "item/completed",
            "turn/started",
            "turn/completed",
            "turn/plan/updated",
            "turn/diff/updated",
            "thread/tokenUsage/updated",
            "hook/started",
            "hook/completed",
            "serverRequest/resolved",
            "error",
            "thread/goal/updated",
            "thread/goal/cleared",
        }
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

    def __init__(self) -> None:
        self.threads: dict[str, Conversation] = {}
        self.listeners: dict[asyncio.Queue, str] = {}

    def receive(self, message: dict) -> None:
        method = message["method"]
        if method == "disconnected":
            for active in self.threads.values():
                active.loaded = False
                active.turn = ""
                active.started.set()
                active.requests.clear()
                self.emit(active.id, "disconnected", {})
            return
        data = message.get("params", {})
        chat = self.threads.get(data.get("threadId"))
        if not chat:
            return
        if "id" in message:
            key = str(message["id"])
            chat.requests[key] = {
                "key": key,
                "id": message["id"],
                "method": method,
                "data": data,
                "canAccept": chat.workspace != "global"
                or method == "item/tool/requestUserInput",
            }
            self.emit(chat.id, "sync", {})
        elif method in self.METHODS:
            self._update(chat, method, data)
            if method in {
                "thread/tokenUsage/updated",
                "hook/started",
                "hook/completed",
                "turn/plan/updated",
            }:
                self.emit(
                    chat.id,
                    "hooks" if method.startswith("hook/") else "state",
                    chat.state(),
                )
            else:
                self.emit(chat.id, method, self._event(method, data))

    def _update(self, chat: Conversation, method: str, data: dict) -> None:
        match method:
            case "turn/started":
                chat.turn = data["turn"]["id"]
                chat.started.set()
                chat.plan = []
                chat.hooks = []
            case "turn/completed":
                if chat.turn == data["turn"]["id"]:
                    chat.turn = ""
                    chat.requests.clear()
            case "turn/plan/updated":
                chat.plan = data["plan"]
            case "thread/tokenUsage/updated":
                chat.usage = data["tokenUsage"]
            case "serverRequest/resolved":
                chat.requests.pop(str(data["requestId"]), None)
            case "hook/started" | "hook/completed":
                run = data["run"]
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

    def _event(self, method: str, data: dict) -> dict:
        if method in {"item/started", "item/completed"}:
            return self.item(data["item"])
        if method == "turn/completed":
            return {"error": (data["turn"].get("error") or {}).get("message")}
        return {
            k: data[k] for k in ("itemId", "delta", "message", "turnId") if k in data
        }

    def item(self, item: dict) -> dict:
        kind = item["type"]
        result = {
            k: item[k]
            for k in (
                "type",
                "id",
                "text",
                "command",
                "aggregatedOutput",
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
        if kind == "fileChange":
            result["changes"] = [{"path": change["path"]} for change in item["changes"]]
        if kind == "userMessage":
            result["text"] = "\n".join(
                part.get("text", "[" + part["type"] + "]") for part in item["content"]
            )
        if kind == "mcpToolCall":
            result["text"] = json.dumps(
                item.get("error") or item.get("result"), ensure_ascii=False
            )[:50000]
        return result

    def emit(self, thread: str, method: str, data: dict) -> None:
        event = json.dumps({"method": method, "data": data}, ensure_ascii=False)
        for queue, selected in self.listeners.items():
            if thread and selected != thread:
                continue
            if queue.full():
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait(("sync", '{"method":"sync","data":{}}'))
            else:
                queue.put_nowait((method, event))

    async def stream(self, chat: Conversation) -> AsyncIterator[bytes]:
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue(128)
        self.listeners[queue] = chat.id
        try:
            yield b'data: {"method":"sync","data":{}}\n\n'
            while True:
                try:
                    method, event = await asyncio.wait_for(queue.get(), 10)
                    yield f"data: {event}\n\n".encode()
                    if method == "disconnected":
                        return
                except TimeoutError:
                    yield b": heartbeat\n\n"
        finally:
            del self.listeners[queue]
