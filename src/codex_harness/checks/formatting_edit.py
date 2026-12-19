from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FormattingEdit:
    path: Path
    original: bytes
    formatted: bytes
    mode: int

    @property
    def changed(self) -> bool:
        return self.formatted != self.original
