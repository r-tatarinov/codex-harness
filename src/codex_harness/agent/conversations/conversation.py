import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from codex_harness.agent.approvals.chat_questions import ChatQuestions
from codex_harness.agent.conversations.agent_tree import AgentTree
from codex_harness.agent.conversations.streaming_item import StreamingItem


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
    service_tier: str | None = None
    routing: dict | None = None
    agent_config: dict = field(default_factory=dict)
    orchestration: dict | None = None
    agents: AgentTree = field(default_factory=AgentTree)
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

    @property
    def busy(self) -> bool:
        return self.starting or self.running

    @property
    def running(self) -> bool:
        return bool(self.turn or self.agents.turns)

    def state(self) -> dict:
        return {
            **self.model_settings(),
            "routing": self.routing,
            "orchestration": self.orchestration,
            **self.agents.view(),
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

    def model_settings(self) -> dict:
        return {
            "model": self.model,
            "effort": self.effort,
            "serviceTier": self.service_tier,
        }

    def configure(self, settings: dict) -> None:
        if "approvalPolicy" in settings:
            self.approval = settings["approvalPolicy"]
        if settings.get("model") is not None:
            self.model = settings["model"]
        if "serviceTier" in settings:
            self.service_tier = settings["serviceTier"] or "default"
        if "reasoningEffort" in settings or "effort" in settings:
            self.effort = (
                settings.get("reasoningEffort") or settings.get("effort") or ""
            )
