import json
from pathlib import Path

from .project_configuration import ProjectConfiguration
from .project_files import ProjectFiles
from .project_settings import SCRIPT_SUFFIXES, ProjectSettings


class StackDetector:
    FILES = ProjectFiles
    PROJECT = ProjectConfiguration

    def detect(self, root: Path) -> tuple[str, ...]:
        found = []
        files = self.FILES(ProjectSettings(str(root)))
        suffixes = {path.suffix for path in files.inputs()}
        if (root / "pyproject.toml").exists() or ".py" in suffixes:
            found.append("python")
        found.extend(self._package_languages(root / "package.json"))
        detected = {
            "javascript": bool(suffixes & SCRIPT_SUFFIXES["javascript"]),
            "typescript": bool(suffixes & SCRIPT_SUFFIXES["typescript"])
            or (root / "tsconfig.json").exists(),
            "vue": ".vue" in suffixes,
            "nuxt": any(root.glob("nuxt.config.*")),
        }
        found.extend(
            (
                name
                for name, present in detected.items()
                if present and name not in found
            )
        )
        return tuple(found or ["python"])

    def _package_languages(self, package: Path) -> list[str]:
        if not package.exists():
            return []
        dependencies = self.PROJECT.declared_packages(
            json.loads(package.read_text(encoding="utf-8"))
        )
        names = ("typescript", "vue", "nuxt")
        return ["javascript", *(name for name in names if name in dependencies)]
