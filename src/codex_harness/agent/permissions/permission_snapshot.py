from dataclasses import dataclass
from pathlib import Path


@dataclass
class PermissionSnapshot:
    path: Path
    previous: str
    revision: str
    version: str | None
    values: dict
    effective: dict
    sources: dict
    profiles: list[dict]
    requirements: dict
    warnings: list[str]
    native: dict
