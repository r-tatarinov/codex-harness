import asyncio
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_harness.api.agent.protocol import AppServer
from codex_harness.api.agent.schema import OUTPUT_LIMIT, Conversation, StreamingItem
from codex_harness.api.agent.service import Agent
from codex_harness.api.application import open_project
from codex_harness.api.workspace import Workspace


class ChatProtocol(AppServer):
    def __init__(self, notify: Callable[[dict], None]) -> None:
        super().__init__(notify)
        self.calls: list[tuple[str, dict]] = []

    async def connect(self) -> None:
        return

    async def call(self, method: str, **params: object) -> dict:
        self.calls.append((method, params))
        await asyncio.sleep(0)
        if method == "config/read":
            return {"config": {}, "origins": {}, "layers": []}
        if method == "turn/steer":
            return {"turnId": params["expectedTurnId"]}
        if method == "turn/start":
            turn = {"id": "turn-" + str(params["threadId"]), "status": "inProgress"}
            self.notify(
                {
                    "method": "turn/started",
                    "params": {"threadId": params["threadId"], "turn": turn},
                }
            )
            return {"turn": turn}
        raise AssertionError(method)


class ChatSmoke:
    def __init__(self, directory: Path) -> None:
        root = directory / "project"
        root.mkdir()
        directory = directory / "ui"
        directory.mkdir()
        space = Workspace(root, directory, open_project)
        self.agent = Agent(space, directory)
        self.server = ChatProtocol(self.agent.receive)
        self.agent.server = self.server
        self.agent.history.server = self.server
        self.agent.permissions.server = self.server
        self.agent.skills.server = self.server
        self.agent.permissions.directory = directory / "permissions"
        self.agent.models = {"example": {"supportedReasoningEfforts": []}}
        self.agent.modes = ["default", "plan"]
        self.first = Conversation("first", root, "shared", loaded=True)
        self.second = Conversation("second", root, "shared", loaded=True)
        self.agent.events.threads = {"first": self.first, "second": self.second}

    async def run(self) -> None:
        await asyncio.gather(
            self.agent.start(
                self.first,
                "First task",
                "example",
                "",
                "default",
                [],
                client_id="first-message",
            ),
            self.agent.start(self.second, "Second task", "example", "", "default", []),
        )
        assert self.first.turn and self.second.turn
        assert self.first.parallel and self.second.parallel
        assert any(
            method == "turn/start"
            and params.get("clientUserMessageId") == "first-message"
            for method, params in self.server.calls
        )
        await self.steering()
        await self.proposal()
        self.questions()
        self.streaming()
        self.legacy_history()
        print(
            "Chat smoke: parallel tasks, steering, plans, questions and bounded output passed"
        )

    async def steering(self) -> None:
        result = await self.agent.steer(
            self.first, self.first.turn, "More detail", [], client_id="next-message"
        )
        assert result["id"] == self.first.turn
        method, payload = self.server.calls[-1]
        assert method == "turn/steer"
        assert payload["expectedTurnId"] == self.first.turn
        assert payload["clientUserMessageId"] == "next-message"
        for action in (
            self.agent.start(self.first, "Duplicate", "example", "", "default", []),
            self.agent.steer(self.first, "stale-turn", "Retain this draft", []),
        ):
            try:
                await action
            except ValueError:
                pass
            else:
                raise AssertionError("An invalid chat operation was accepted")

    async def proposal(self) -> None:
        self.agent.receive(
            {
                "method": "item/completed",
                "params": {
                    "threadId": "first",
                    "turnId": self.first.turn,
                    "item": {
                        "type": "plan",
                        "id": "proposal",
                        "text": "Use the existing component.",
                    },
                },
            }
        )
        self.agent.receive(
            {
                "method": "turn/completed",
                "params": {
                    "threadId": "first",
                    "turn": {"id": self.first.turn},
                },
            }
        )
        assert self.first.state()["proposal"] == "proposal"
        try:
            await self.agent.start(
                self.first, "Execute", "example", "", "default", [], "stale-plan"
            )
        except ValueError:
            pass
        else:
            raise AssertionError("A stale plan was accepted")
        await self.agent.start(
            self.first, "Execute", "example", "", "default", [], "proposal"
        )
        assert self.first.proposal == ""

    def questions(self) -> None:
        questions = self.first.questions
        assert questions.observe(
            {
                "type": "agentMessage",
                "id": "question",
                "delivery": "async",
                "questions": [{"title": "Choose", "options": ["One", "Two"]}],
            }
        )
        assert questions.pending["question"]
        with questions.reply("question", {"0": "Two"}) as reply:
            assert "Two" in reply
        assert not questions.pending

    def streaming(self) -> None:
        item = {"type": "agentMessage", "id": "reply", "text": ""}
        live = StreamingItem(item)
        assert len(live.append("x" * (OUTPUT_LIMIT + 10))) == OUTPUT_LIMIT
        assert live.append("extra") == ""
        assert live.snapshot()["deferred"]
        preview = self.agent.events.item(
            item | {"text": "x" * (OUTPUT_LIMIT * 2)}, "turn", defer_output=True
        )
        assert preview["deferred"] and len(preview["text"]) == OUTPUT_LIMIT
        reasoning = {
            "type": "reasoning",
            "id": "reasoning",
            "summary": ["x" * (OUTPUT_LIMIT * 2)],
        }
        preview = self.agent.events.item(reasoning, "turn", defer_output=True)
        assert preview["deferred"] and "summary" not in preview
        assert len(preview["text"]) == OUTPUT_LIMIT
        assert len(self.agent.events.output(reasoning)) == OUTPUT_LIMIT * 2

    def legacy_history(self) -> None:
        history = self.agent.history
        records = [
            {"id": "legacy", "items": [{"id": str(index)} for index in range(120)]}
        ]
        page = {"backwardsCursor": "stable-turn", "nextCursor": "older-turn"}
        turns, older, newer = history._legacy_window(
            records, page, None, None, "desc", "desc"
        )
        assert len(turns[0]["items"]) == history.PAGE_SIZE
        assert turns[0]["items"][0]["id"] == "100"
        assert older and newer
        assert history._legacy_position(older, "desc") == ("stable-turn", 100, "asc")


with TemporaryDirectory(prefix="harness-chat-") as temporary:
    asyncio.run(ChatSmoke(Path(temporary)).run())
