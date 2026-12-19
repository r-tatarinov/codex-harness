import json
from pathlib import Path

from codex_harness.checks.analyzers.frontend.packages import LOCKFILES, PACKAGE_PINS
from codex_harness.checks.analyzers.frontend.project_packages import ProjectPackages
from codex_harness.checks.projects.project_configuration import ProjectConfiguration
from codex_harness.checks.projects.project_settings import ProjectSettings


class FrontendDependencies:
    PROJECT_PACKAGES = ProjectPackages
    PROJECT = ProjectConfiguration

    def __init__(self, settings: ProjectSettings) -> None:
        self.settings = settings
        self.packages = self.PROJECT_PACKAGES(settings.path)
        self.environment = self.packages.environment

    def dependency_plan(
        self, manager: str | None = None, *, install: bool = False
    ) -> tuple[str | None, tuple[str, ...]]:
        required = self.required_packages()
        if not install:
            provided = set()
            for tool in self.settings.frontend_analyzers:
                packages = self.tool_packages(tool)
                if self.environment.resolve(packages) == self.environment.shared:
                    provided.update(packages - {"nuxt"})
            required = tuple(
                pin for pin in required if pin.rsplit("@", 1)[0] not in provided
            )
        if not required:
            return (None, ())
        root = self.settings.path
        package = root / "package.json"
        raw = (
            json.loads(package.read_text(encoding="utf-8")) if package.exists() else {}
        )
        existing = self.PROJECT.declared_packages(raw)
        if manager is None:
            manager = self.packages.package_manager(raw)
        elif manager not in LOCKFILES:
            raise ValueError("Unsupported package manager")
        if install and manager is None:
            raise ValueError("Multiple lockfiles; select --package-manager explicitly")
        return (manager, self._missing_packages(root, required, existing))

    def required_packages(self) -> tuple[str, ...]:
        names: set[str] = set()
        for tool in self.settings.frontend_analyzers:
            names.update(self.tool_packages(tool))
        packages = tuple(
            f"{name}@{PACKAGE_PINS[name]}" for name in sorted(names - {"nuxt"})
        )
        return (*packages, "nuxt") if "nuxt" in names else packages

    def tool_packages(self, tool: str) -> set[str]:
        if tool == "prettier":
            return {"prettier"}
        if tool in {"tsc", "vue-tsc"}:
            names = {"typescript"}
            if tool == "vue-tsc":
                names.add(tool)
            if self.settings.allows_nuxt_preparation:
                names.add("nuxt")
            return names
        names = {"eslint", "eslint-plugin-sonarjs"}
        stack = set(self.settings.languages)
        if stack & {"typescript", "vue", "nuxt"}:
            names.update({"typescript", "typescript-eslint"})
        if stack & {"vue", "nuxt"}:
            names.update({"eslint-plugin-vue", "vue-eslint-parser"})
        return names

    def _missing_packages(
        self, root: Path, required: tuple[str, ...], declared: dict
    ) -> tuple[str, ...]:
        missing = []
        for pin in required:
            name = pin.rsplit("@", 1)[0]
            if name == "nuxt" and name not in declared:
                continue
            if not (root / "node_modules" / name / "package.json").is_file():
                missing.append(name if name in declared else pin)
        return tuple(missing)
