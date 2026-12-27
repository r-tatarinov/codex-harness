import base64
import json

from codex_harness.agent.conversations.agent_events import AgentEvents
from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.conversations.streaming_item import OUTPUT_LIMIT


class TurnHistory:
    PAGE_SIZE = 20

    def __init__(self, server: AppServer, events: AgentEvents) -> None:
        self.server = server
        self.events = events

    async def inputs(self, chat: Conversation, cursor: str | None) -> dict:
        messages = []
        for _ in range(5):
            records, cursor, _ = await self.page(chat, cursor)
            for record in reversed(records):
                messages.extend(self._prompts(record))
            if messages or not cursor:
                break
        return {"messages": messages, "cursor": cursor}

    def _prompts(self, record: dict) -> list[str]:
        messages = []
        for item in reversed(record["items"]):
            if item["type"] != "userMessage":
                continue
            parts = [part["text"] for part in item["content"] if part["type"] == "text"]
            while (
                len(parts) > 1
                and parts[-1].startswith("Attached text file ")
                and ":\n" in parts[-1]
            ):
                parts.pop()
            if parts:
                messages.append(parts[-1])
        return messages

    async def list_turns(
        self, chat: Conversation, cursor: str | None = None, direction: str = "desc"
    ) -> dict:
        records, next_cursor, backwards = await self.page(
            chat, cursor, direction=direction
        )
        if chat.paginated and records and not cursor and not chat.turn:
            latest = await self._latest(chat)
            if latest and latest["id"] == records[-1]["id"] and latest.get("error"):
                records[-1]["error"] = latest["error"]["message"]
        if not cursor and not chat.turn and records and not chat.agents.nodes:
            for item in records[-1]["items"]:
                chat.agents.observe(chat.id, item)
            await self.refresh_agents(chat)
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

    async def refresh_agents(self, chat: Conversation) -> None:
        nodes = chat.agents.nodes
        keys = [key for key, node in nodes.items() if node.get("effort") == "disabled"]
        if not keys:
            return
        result = await self.server.optional(
            "thread/list",
            ancestorThreadId=chat.id,
            includedThreadIds=keys,
            limit=len(keys),
            sourceKinds=["subAgent", "subAgentThreadSpawn"],
            modelProviders=[],
            useStateDbOnly=True,
        )
        if nodes is not chat.agents.nodes:
            return
        for thread in result.get("data", []):
            node = nodes.get(thread["id"])
            if not node or node.get("effort") != "disabled":
                continue
            if thread["cwd"] == str(chat.root) and node["parent"] == thread.get(
                "parentThreadId"
            ):
                node["effort"] = thread.get("reasoningEffort")
        self.events.publish_agents(chat)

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
