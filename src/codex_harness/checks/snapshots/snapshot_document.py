from pathlib import Path

from codex_harness.checks.analyzers.tool_finding import ToolFinding

from .file_state import FileState
from .snapshot import Snapshot


class SnapshotDocument:
    def parse(self, raw: dict, fallback_cwd: Path) -> Snapshot:
        version = raw.get("schema_version", 1)
        if type(version) is not int or version not in {1, 2}:
            raise ValueError("Invalid snapshot schema version")
        if version == 2 and (not isinstance(raw.get("findings"), list)):
            raise ValueError("Snapshot findings must be a list")
        if version == 1 and "findings" in raw:
            raise ValueError("Legacy snapshot cannot contain stored findings")
        files = {path: self._file_state(state) for path, state in raw["files"].items()}
        findings = None
        if version == 2:
            findings = tuple(ToolFinding(**item) for item in raw["findings"])
        return Snapshot(
            Path(raw.get("cwd", fallback_cwd)),
            files,
            raw.get("tool_use_id"),
            findings,
        )

    def _file_state(self, state: dict) -> FileState:
        exists = state["exists"]
        if type(exists) is not bool:
            raise TypeError("Invalid snapshot file existence")
        content = state["content"]
        valid = isinstance(content, str) if exists else content is None
        if not valid:
            raise ValueError("Invalid snapshot file content")
        return FileState(exists=exists, content=content)
