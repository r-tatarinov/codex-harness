from dataclasses import dataclass, field


@dataclass(slots=True)
class TurnUsage:
    day: str
    model: str = ""
    effort: str = ""
    started: bool = False
    duration: int | None = None
    recorded: bool = False
    snapshots: list[tuple[str, dict]] = field(default_factory=list)
