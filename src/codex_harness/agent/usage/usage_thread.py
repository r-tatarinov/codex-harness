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
