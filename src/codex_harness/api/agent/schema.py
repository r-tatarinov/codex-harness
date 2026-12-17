import asyncio
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path

from .questions import ChatQuestions

OUTPUT_LIMIT = 16384


@dataclass
class StreamingItem:
    item: dict
    text: StringIO = field(default_factory=StringIO, init=False)

    def append(self, delta: str) -> str:
        key = "aggregatedOutput" if self.item["type"] == "commandExecution" else "text"
        remaining = max(
            0, OUTPUT_LIMIT - len(self.item.get(key, "")) - self.text.tell()
        )
        if len(delta) > remaining:
            self.item["deferred"] = True
        delta = delta[:remaining]
        self.text.write(delta)
        return delta

    def snapshot(self) -> dict:
        key = "aggregatedOutput" if self.item["type"] == "commandExecution" else "text"
        return self.item | {key: self.item.get(key, "") + self.text.getvalue()}


@dataclass
class Conversation:
    id: str
    root: Path
    workspace: str
    loaded: bool = False
    lifecycle: asyncio.Lock = field(default_factory=asyncio.Lock)
    unloaded: asyncio.Event = field(default_factory=asyncio.Event)
    model: str = ""
    effort: str = ""
    routing: dict | None = None
    approval: str | dict | None = None
    permission_revision: str = ""
    mcp_revision: str = ""
    mcp: dict = field(default_factory=dict)
    paginated: bool = False
    starting: bool = False
    started: asyncio.Event = field(default_factory=asyncio.Event)
    turn: str = ""
    usage: dict = field(default_factory=dict)
    plan: list = field(default_factory=list)
    proposal: str = ""
    parallel: bool = False
    requests: dict[str, dict] = field(default_factory=dict)
    streaming: dict[str, StreamingItem] = field(default_factory=dict)
    questions: ChatQuestions = field(default_factory=ChatQuestions)
    hooks: list = field(default_factory=list)
    previews: set[str] = field(default_factory=set)
    memory: bool = False
    rollout: Path | None = None

    def state(self) -> dict:
        return {
            "model": self.model,
            "effort": self.effort,
            "routing": self.routing,
            "approval": self.approval,
            "active": self.turn,
            "usage": self.usage,
            "plan": self.plan,
            "proposal": self.proposal,
            "parallel": self.parallel,
            "approvals": list(self.requests.values()),
            "questions": self.questions.pending,
            "hooks": self.hooks,
            "memory": self.memory,
        }

    def configure(self, settings: dict) -> None:
        if "approvalPolicy" in settings:
            self.approval = settings["approvalPolicy"]
        if settings.get("model") is not None:
            self.model = settings["model"]
        if "reasoningEffort" in settings or "effort" in settings:
            self.effort = (
                settings.get("reasoningEffort") or settings.get("effort") or ""
            )
