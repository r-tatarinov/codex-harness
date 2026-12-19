from dataclasses import dataclass
from pathlib import Path

from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.formatting_edit import FormattingEdit


@dataclass(frozen=True)
class FormattingPlan:
    root: Path
    settings: QualityConfig
    edits: tuple[FormattingEdit, ...]
    skipped: tuple[Path, ...]
