import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chat_protocol import ChatProtocol

from codex_harness.agent.conversations.agent import Agent
from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.conversations.streaming_item import OUTPUT_LIMIT, StreamingItem
from codex_harness.api.application import open_project
from codex_harness.workspace.workspace import Workspace


class ChatSmoke:
    AGENT = Agent
    CHAT_PROTOCOL = ChatProtocol
    WORKSPACE = Workspace

    def __init__(self, directory: Path) -> None:
        root = directory / "project"
        root.mkdir()
        directory = directory / "ui"
        directory.mkdir()
        space = self.WORKSPACE(root, directory, open_project)
        with patch.object(self.AGENT, "APP_SERVER", self.CHAT_PROTOCOL):
            self.agent = self.AGENT(space, directory)
        self.server = cast(ChatProtocol, self.agent.server)
        self.agent.permissions.directory = directory / "permissions"
        self.agent.catalog.models = {
            "example": {
                "supportedReasoningEfforts": [],
                "additionalSpeedTiers": ["fast"],
            }
        }
        self.agent.catalog.modes = ["default", "plan"]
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
            self.agent.start(
                self.second, "Second task", "example", "", "default", [], speed="fast"
            ),
        )
        assert self.first.turn and self.second.turn
        assert self.first.parallel and self.second.parallel
        assert any(
            method == "turn/start"
            and params.get("clientUserMessageId") == "first-message"
            and "serviceTier" not in params
            for method, params in self.server.calls
        )
        assert any(
            method == "turn/start"
            and params["threadId"] == self.second.id
            and params["serviceTier"] == "fast"
            for method, params in self.server.calls
        )
        await self.steering()
        await self.proposal()
        self.questions()
        self.streaming()
        self.legacy_history()
        await self.model_selection()
        await self.speed_selection()
        await asyncio.gather(*self.agent.pending)
        print(
            "Chat smoke: parallel tasks, speed, steering, plans, questions and bounded output passed"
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

    async def model_selection(self) -> None:
        self.agent.catalog.models = {
            "catalog-default": {
                "model": "catalog-default",
                "isDefault": True,
                "defaultReasoningEffort": "low",
                "supportedReasoningEfforts": [{"reasoningEffort": "low"}],
            },
            "configured": {
                "model": "configured",
                "serviceTiers": [{"id": "priority"}],
                "isDefault": False,
                "defaultReasoningEffort": "low",
                "supportedReasoningEfforts": [{"reasoningEffort": "high"}],
            },
        }
        self.server.config = {
            "model": "configured",
            "model_reasoning_effort": "high",
            "service_tier": "fast",
        }
        assert self.agent.catalog.supports_fast("configured")
        assert not self.agent.catalog.supports_fast("catalog-default")
        project = self.agent.threads.space.current
        assert await self.agent.defaults(project, project.ref.id) == {
            "model": "configured",
            "effort": "high",
            "serviceTier": "fast",
            "fastEnabled": True,
        }
        self.first.turn = ""
        await self.agent.start(
            self.first,
            "Synthetic model choice",
            "configured",
            "high",
            "plan",
            [],
            speed="standard",
        )
        payload = self.server.calls[-1][1]
        assert payload["serviceTier"] is None
        assert payload["collaborationMode"]["settings"]["model"] == "configured"
        assert payload["collaborationMode"]["settings"]["reasoning_effort"] == "high"
        self.agent.receive(
            {
                "method": "thread/settings/updated",
                "params": {
                    "threadId": "first",
                    "threadSettings": {
                        "model": "configured",
                        "effort": "high",
                        "approvalPolicy": "never",
                        "serviceTier": "default",
                    },
                },
            }
        )
        self.agent.receive(
            {
                "method": "model/rerouted",
                "params": {
                    "threadId": "first",
                    "turnId": self.first.turn,
                    "fromModel": "configured",
                    "toModel": "catalog-default",
                    "reason": "highRiskCyberActivity",
                },
            }
        )
        state = self.first.state()
        assert state["model"] == "configured" and state["effort"] == "high"
        assert state["serviceTier"] == "default"
        assert state["routing"]["toModel"] == "catalog-default"

    async def speed_selection(self) -> None:
        settings = self.agent.catalog.settings
        root = self.first.root
        inherited = await settings("configured", "high", "default", root, "inherit")
        assert inherited["serviceTier"] == "fast"
        self.server.config["features"] = {"fast_mode": False}
        disabled = await settings("configured", "high", "default", root, "inherit")
        assert disabled["serviceTier"] is None
        try:
            await settings("configured", "high", "default", root, "fast")
        except ValueError as exc:
            assert "Fast" in str(exc)
        else:
            raise AssertionError("Fast mode was enabled against the Codex setting")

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
        failed = {
            "type": "mcpToolCall",
            "id": "failed-tool",
            "status": "failed",
            "error": {"message": "HTTP 404: fixture not found"},
        }
        preview = self.agent.events.item(failed, "turn", defer_output=True)
        assert preview["failure"] == "HTTP 404: fixture not found"
        assert not preview["approvalBlocked"]
        assert preview["deferred"] and "aggregatedOutput" not in preview
        failed["error"] = {
            "message": "MCP tool call requires approval, but approval policy is never"
        }
        blocked = self.agent.events.item(failed, "turn", defer_output=False)
        assert blocked["approvalBlocked"]

    def legacy_history(self) -> None:
        history = self.agent.turns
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
