import asyncio
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Conversation:
    id: str
    root: Path
    workspace: str
    loaded: bool = False
    starting: bool = False
    started: asyncio.Event = field(default_factory=asyncio.Event)
    turn: str = ""
    usage: dict = field(default_factory=dict)
    plan: list = field(default_factory=list)
    requests: dict[str, dict] = field(default_factory=dict)
    hooks: list = field(default_factory=list)
    previews: set[str] = field(default_factory=set)
    memory: bool = False
    rollout: Path | None = None

    def state(self) -> dict:
        return {
            "active": self.turn,
            "usage": self.usage,
            "plan": self.plan,
            "approvals": list(self.requests.values()),
            "hooks": self.hooks,
            "memory": self.memory,
        }
