import importlib.util
from pathlib import Path


class PythonAnalyzer:
    name: str
    suffixes = frozenset({".py"})
    project_suffixes = suffixes
    project_only = False
    project_priority = 10

    def available(self, root: Path) -> bool:
        return importlib.util.find_spec(self.name) is not None
