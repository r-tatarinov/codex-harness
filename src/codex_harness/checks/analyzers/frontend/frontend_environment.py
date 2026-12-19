import json
import os
import shutil
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.configuration_table import ConfigurationTable
from codex_harness.checks.config.paths import HARNESS_ROOT


class FrontendEnvironment:
    CONFIGURATION_TABLE = ConfigurationTable
    FILE = AtomicFile

    def __init__(self, project: Path, shared: Path | None = None) -> None:
        self.project = project
        self.table = self.CONFIGURATION_TABLE()
        self.shared = shared if shared is not None else HARNESS_ROOT / "tools/frontend"

    def resolve(self, packages: set[str]) -> Path:
        required = packages - {"nuxt"}
        if required and self._complete(self.shared, required):
            return self.shared
        return self.project

    def version(self, root: Path, name: str) -> str | None:
        path = root / "node_modules" / name / "package.json"
        if not path.is_file() or not path.resolve().is_relative_to(root):
            return None
        try:
            file = self.FILE(path)
            manifest = file.read_json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
        if isinstance(manifest, dict) and isinstance(manifest.get("version"), str):
            return manifest["version"]
        return None

    def executable(self, name: str) -> str | None:
        found = shutil.which(name)
        if found is not None:
            return str(Path(found).absolute())
        record = self.FILE(self.shared / "runtime.json")
        if not record.path.is_file():
            return None
        values = self.table.require(record.read_json(), "frontend runtime")
        value = values.get(name)
        if value is None:
            return None
        if not isinstance(value, str) or not Path(value).is_absolute():
            raise ValueError(f"Invalid frontend runtime executable: {name}")
        return value if Path(value).is_file() and os.access(value, os.X_OK) else None

    def _complete(self, root: Path, packages: set[str]) -> bool:
        return all(
            (root / "node_modules" / name / "package.json").is_file()
            for name in packages
        )
