from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TypedDict

from ..analyzers.schema import SourceDocument, ToolFinding


class FileState(TypedDict):
    exists: bool
    content: str | None


@dataclass(frozen=True)
class Snapshot:
    cwd: Path
    files: dict[str, FileState]
    tool_use_id: str | None = None
    findings: tuple[ToolFinding, ...] | None = None

    def payload(self) -> dict:
        payload: dict = {
            "tool_use_id": self.tool_use_id,
            "cwd": str(self.cwd),
            "files": self.files,
        }
        if self.findings is not None:
            payload["schema_version"] = 2
            payload["findings"] = [asdict(item) for item in self.findings]
        return payload

    def documents(self, selected: set[str] | None = None) -> tuple[SourceDocument, ...]:
        return tuple(
            (
                SourceDocument(Path(name), value["content"], self.cwd)
                for name, value in self.files.items()
                if value["content"] is not None
                and (selected is None or name in selected)
            )
        )
