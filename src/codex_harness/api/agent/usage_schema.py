from dataclasses import dataclass, field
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


@dataclass(slots=True)
class TurnUsage:
    day: str
    model: str = ""
    effort: str = ""
    started: bool = False
    duration: int | None = None
    recorded: bool = False
    snapshots: list[tuple[str, dict]] = field(default_factory=list)


@dataclass
class SessionUsage:
    rows: dict[tuple[str, str, str], dict] = field(default_factory=dict)
    limits: dict[tuple[str, str], dict] = field(default_factory=dict)
    unknown: bool = False
    partial: bool = False
    legacy: bool = False
