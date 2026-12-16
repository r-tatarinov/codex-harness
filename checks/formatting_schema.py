from dataclasses import dataclass
from pathlib import Path

from .config.schema import QualityConfig


@dataclass(frozen=True)
class FormattingEdit:
    path: Path
    original: bytes
    formatted: bytes
    mode: int

    @property
    def changed(self) -> bool:
        return self.formatted != self.original


@dataclass(frozen=True)
class FormattingPlan:
    root: Path
    settings: QualityConfig
    edits: tuple[FormattingEdit, ...]
    skipped: tuple[Path, ...]
