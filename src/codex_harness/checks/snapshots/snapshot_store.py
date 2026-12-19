from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile

from .file_state import FileState
from .snapshot import Snapshot
from .snapshot_document import SnapshotDocument


class SnapshotStore:
    SNAPSHOT_DOCUMENT = SnapshotDocument
    FILE = AtomicFile

    def __init__(self) -> None:
        self.parser = self.SNAPSHOT_DOCUMENT()

    def capture(self, paths: Sequence[Path], cwd: Path, tool_use_id: str) -> Snapshot:
        return Snapshot(
            cwd, {str(path): self._file_state(path) for path in paths}, tool_use_id
        )

    def verify_unchanged(self, snapshot: Snapshot, stage: str) -> None:
        for name, state in snapshot.files.items():
            if self._file_state(Path(name)) != state:
                raise ValueError(f"Files changed during {stage}")

    def write(self, path: Path, snapshot: Snapshot) -> None:
        file = self.FILE(path)
        file.write_json(snapshot.payload())

    @contextmanager
    def consume(self, path: Path) -> Iterator[Snapshot]:
        claimed = path.with_suffix(".processing")
        if claimed.exists():
            raise ValueError(
                "Interrupted snapshot verification requires a new operation"
            )
        try:
            path.replace(claimed)
        except FileNotFoundError as exc:
            raise ValueError(
                "Required baseline is missing or was already consumed"
            ) from exc
        try:
            file = self.FILE(claimed)
            yield self.parser.parse(file.read_json(), Path.cwd())
        finally:
            claimed.unlink(missing_ok=True)

    def changed_paths(self, before: Snapshot, after: Snapshot) -> set[str]:
        if before.tool_use_id != after.tool_use_id:
            raise ValueError("Snapshot tool_use_id does not match the hook")
        if before.cwd != after.cwd:
            raise ValueError("Snapshot cwd does not match the hook")
        return {
            name for name, state in before.files.items() if after.files[name] != state
        }

    def _file_state(self, path: Path) -> FileState:
        try:
            content = path.read_bytes().decode("utf-8")
        except FileNotFoundError:
            return FileState(exists=False, content=None)
        return FileState(exists=True, content=content)
