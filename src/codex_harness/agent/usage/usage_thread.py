from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class UsageThread:
    id: str
    workspace: str
    root: Path
    path: Path
    title: str
    archived: bool
    parent: str | None
    fork: bool
    role: str = ""

    @property
    def agent(self) -> str:
        if not self.parent:
            return "coordinator"
        return self.role.rpartition("/")[2] or "subagent"
