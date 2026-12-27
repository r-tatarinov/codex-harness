from dataclasses import dataclass, field


@dataclass
class SessionUsage:
    children: set[str] = field(default_factory=set)
    rows: dict[tuple[str, str, str], dict] = field(default_factory=dict)
    limits: dict[tuple[str, str], dict] = field(default_factory=dict)
    unknown: bool = False
    partial: bool = False
    legacy: bool = False
