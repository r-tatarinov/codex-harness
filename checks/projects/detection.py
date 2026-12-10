import json
from pathlib import Path

from .files import ProjectFiles
from .schema import ProjectSettings


class StackDetector:
    def detect(self, root: Path) -> tuple[str, ...]:
        found = []
        suffixes = {
            path.suffix for path in ProjectFiles(ProjectSettings(str(root))).sources()
        }
        if (root / "pyproject.toml").exists() or ".py" in suffixes:
            found.append("python")
        package = root / "package.json"
        if package.exists():
            raw = json.loads(package.read_text())
            dependencies = {
                **raw.get("dependencies", {}),
                **raw.get("devDependencies", {}),
            }
            found.append("javascript")
            for package_name, language in (
                ("typescript", "typescript"),
                ("vue", "vue"),
                ("nuxt", "nuxt"),
            ):
                if package_name in dependencies:
                    found.append(language)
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
