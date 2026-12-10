from pathlib import Path

from ..analyzers.schema import ToolFinding
from .schema import FileState, Snapshot


def parse_snapshot(raw: dict, fallback_cwd: Path) -> Snapshot:
    version = raw.get("schema_version", 1)
    if type(version) is not int or version not in {1, 2}:
        raise ValueError("Invalid snapshot schema version")
    if version == 2:
        if not isinstance(raw.get("findings"), list):
            raise ValueError("Snapshot findings must be a list")
    elif "findings" in raw:
        raise ValueError("Legacy snapshot cannot contain stored findings")
    files: dict[str, FileState] = {}
    for path, state in raw["files"].items():
        if type(state["exists"]) is not bool:
            raise TypeError("Invalid snapshot file existence")
        content = state["content"]
        if not (isinstance(content, str) if state["exists"] else content is None):
            raise ValueError("Invalid snapshot file content")
        files[path] = FileState(exists=state["exists"], content=content)
    findings = (
        None
        if "findings" not in raw
        else tuple(ToolFinding(**item) for item in raw["findings"])
    )
    return Snapshot(
        Path(raw.get("cwd", fallback_cwd)), files, raw.get("tool_use_id"), findings
    )
