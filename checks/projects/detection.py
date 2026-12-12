import json
from pathlib import Path

from .files import ProjectFiles
from .parsing import declared_packages
from .schema import ProjectSettings


class StackDetector:
    def detect(self, root: Path) -> tuple[str, ...]:
        found = []
        suffixes = {
            path.suffix for path in ProjectFiles(ProjectSettings(str(root))).inputs()
        }
        if (root / "pyproject.toml").exists() or ".py" in suffixes:
            found.append("python")
        found.extend(self._package_languages(root / "package.json"))
        detected = {
            "javascript": bool(suffixes & {".js", ".jsx", ".mjs", ".cjs"}),
            "typescript": bool(suffixes & {".ts", ".tsx", ".mts", ".cts"})
            or (root / "tsconfig.json").exists(),
            "vue": ".vue" in suffixes,
            "nuxt": any(root.glob("nuxt.config.*")),
        }
        found.extend(
            name for name, present in detected.items() if present and name not in found
        )
        return tuple(found or ["python"])

    def _package_languages(self, package: Path) -> list[str]:
        if not package.exists():
            return []
        dependencies = declared_packages(
            json.loads(package.read_text(encoding="utf-8"))
        )
        names = ("typescript", "vue", "nuxt")
        return ["javascript", *(name for name in names if name in dependencies)]
