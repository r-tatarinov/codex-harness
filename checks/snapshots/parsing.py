from dataclasses import asdict
from pathlib import Path

from ..analyzers.schema import SourceDocument, ToolFinding
from .schema import FileState, Snapshot


def parse_snapshot(raw: dict, fallback_cwd: Path) -> Snapshot:
    version = raw.get("schema_version", 1)
    if type(version) is not int or version not in {1, 2}:
        raise ValueError("Invalid snapshot schema version")
    if version == 2 and not isinstance(raw.get("findings"), list):
        raise ValueError("Snapshot findings must be a list")
    if version == 1 and "findings" in raw:
        raise ValueError("Legacy snapshot cannot contain stored findings")
    files = {path: parse_file_state(state) for path, state in raw["files"].items()}
    findings = None
    if version == 2:
        findings = tuple(ToolFinding(**item) for item in raw["findings"])
    return Snapshot(
        Path(raw.get("cwd", fallback_cwd)), files, raw.get("tool_use_id"), findings
    )


def parse_file_state(state: dict) -> FileState:
    exists = state["exists"]
    if type(exists) is not bool:
        raise TypeError("Invalid snapshot file existence")
    content = state["content"]
    valid = isinstance(content, str) if exists else content is None
    if not valid:
        raise ValueError("Invalid snapshot file content")
    return FileState(exists=exists, content=content)


def snapshot_payload(snapshot: Snapshot) -> dict:
    payload: dict = {
        "tool_use_id": snapshot.tool_use_id,
        "cwd": str(snapshot.cwd),
        "files": snapshot.files,
    }
    if snapshot.findings is not None:
        payload["schema_version"] = 2
        payload["findings"] = [asdict(item) for item in snapshot.findings]
    return payload


def snapshot_documents(
    snapshot: Snapshot, selected: set[str] | None = None
) -> tuple[SourceDocument, ...]:
    return tuple(
        SourceDocument(Path(name), value["content"], snapshot.cwd)
        for name, value in snapshot.files.items()
        if value["content"] is not None and (selected is None or name in selected)
    )
