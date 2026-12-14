import os
import shutil
from pathlib import Path

from ...config.parsing import expect_table
from ...config.paths import HARNESS_ROOT
from ...storage import AtomicFile


class FrontendEnvironment:
    def __init__(self, project: Path, shared: Path | None = None) -> None:
        self.project = project
        self.shared = shared if shared is not None else HARNESS_ROOT / "tools/frontend"

    def resolve(self, packages: set[str]) -> Path:
        required = packages - {"nuxt"}
        if self._complete(self.project, required):
            return self.project
        if self._complete(self.shared, required):
            return self.shared
        return self.project

    def executable(self, name: str) -> str | None:
        found = shutil.which(name)
        if found is not None:
            return str(Path(found).absolute())
        record = AtomicFile(self.shared / "runtime.json")
        if not record.path.is_file():
            return None
        values = expect_table(record.read_json(), "frontend runtime")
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
