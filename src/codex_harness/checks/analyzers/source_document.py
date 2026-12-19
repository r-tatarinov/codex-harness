from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SourceDocument:
    path: Path
    source: str
    cwd: Path | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", self.path.resolve())

    @property
    def working_directory(self) -> Path:
        return self.cwd or self.path.parent
