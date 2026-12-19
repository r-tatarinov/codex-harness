import tempfile
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile

from .check import Check


class StorageProbe:
    ATOMIC_FILE = AtomicFile

    def run(self, root: Path) -> Check:
        existing = root
        while not existing.exists():
            existing = existing.parent
        with tempfile.TemporaryDirectory(
            prefix=".harness-doctor-", dir=existing
        ) as directory:
            file = self.ATOMIC_FILE(Path(directory) / "probe.json")
            file.write_json({"probe": True})
            if file.read_json() != {"probe": True}:
                raise ValueError("State storage readback failed")
        return Check(
            "State storage",
            "PASS",
            f"Atomic write/read in {existing}; isolated smoke also checks locks",
        )
