from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Installation:
    python: Path
    pre: Path
    post: Path
    version: str
