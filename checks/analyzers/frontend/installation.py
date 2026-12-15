import json
import os
import subprocess
from pathlib import Path

from codex_harness.checks.projects.parsing import ProjectConfiguration

from ...projects.schema import ProjectSettings
from .environment import FrontendEnvironment

LOCKFILES = {"pnpm": "pnpm-lock.yaml", "yarn": "yarn.lock", "npm": "package-lock.json"}
PACKAGE_PINS = {
    "eslint": "10.16.0",
    "typescript-eslint": "8.75.0",
    "eslint-plugin-vue": "10.13.0",
    "vue-eslint-parser": "10.5.1",
    "eslint-plugin-sonarjs": "4.2.3",
    "typescript": "6.0.3",
    "vue-tsc": "3.4.1",
    "prettier": "3.10.2",
}


class FrontendDependencies:
    PROJECT = ProjectConfiguration

    def __init__(self, settings: ProjectSettings) -> None:
        self.settings = settings
        self.packages = ProjectPackages(settings.path)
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


class ProjectPackages:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.environment = FrontendEnvironment(root)

    def install_dependencies(
        self, manager: str, packages: tuple[str, ...], *, quiet: bool
    ) -> None:
        node = self.environment.executable("node")
        if node is None:
            raise RuntimeError("Node is missing; Harness never installs Node")
        binary = self.environment.executable(manager)
        if binary is None:
            raise RuntimeError(
                f"Install {manager} yourself before installing dependencies"
            )
        arguments = self._install_arguments(manager, packages)
        output = subprocess.DEVNULL if quiet else None
        command = [binary]
        if os.name == "nt" and manager == "npm":
            script = Path(binary).parent / "node_modules/npm/bin/npm-cli.js"
            if not script.is_file():
                raise RuntimeError(
                    "Cannot find npm-cli.js beside the installed npm launcher"
                )
            command = [node, str(script)]
        subprocess.run(
            [*command, *arguments],
            cwd=self.root,
            stdin=output,
            stdout=output,
            stderr=output,
            check=True,
            timeout=300,
        )

    def package_manager(self, raw: dict) -> str | None:
        value = raw.get("packageManager", "")
        if not isinstance(value, str):
            raise TypeError("packageManager must be a string")
        declared = value.partition("@")[0]
        found = [
            name for name, file in LOCKFILES.items() if (self.root / file).exists()
        ]
        if len(found) > 1:
            return None
        if declared in LOCKFILES:
            return declared
        return found[0] if found else "npm"

    def _install_arguments(self, manager: str, packages: tuple[str, ...]) -> list[str]:
        additions = [pin for pin in packages if pin.rfind("@") > 0]
        if manager == "npm":
            args = ["--prefix", str(self.root), "--global=false", "install"]
            return (
                [*args, "--save-dev", "--save-exact", *additions] if additions else args
            )
        return ["add", "-D", "-E", *additions] if additions else ["install"]
