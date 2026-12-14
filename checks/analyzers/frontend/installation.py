import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path

from ...config.schema import QualityConfig, ToolConfig
from ...projects.parsing import declared_packages
from ...projects.schema import ProjectSettings
from .environment import FrontendEnvironment
from .process import NodeProcess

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


def probe(process: NodeProcess, config: ToolConfig) -> None:
    configuration = replace(config, options={**config.options, "probe": True})
    process.execute(config.name, (), configuration)


def prepare_nuxt(process: NodeProcess, settings: QualityConfig) -> None:
    project = settings.project
    if project is None or not project.prepares_nuxt:
        return
    if any((project.path / ".nuxt").glob("tsconfig*.json")):
        return
    tool = settings.tools["vue-tsc" if "vue-tsc" in project.analyzers else "tsc"]
    configuration = replace(
        tool,
        timeout_seconds=project.project_timeout,
        options={**tool.options, "stage": "project"},
    )
    process.execute(tool.name, (), configuration)


def dependency_plan(
    settings: ProjectSettings, manager: str | None = None, *, install: bool = False
) -> tuple[str | None, tuple[str, ...]]:
    required = required_packages(settings)
    if not install:
        environment = FrontendEnvironment(settings.path)
        provided = set()
        for tool in settings.frontend_analyzers:
            packages = tool_packages(tool, settings)
            if environment.resolve(packages) == environment.shared:
                provided.update(packages - {"nuxt"})
        required = tuple(
            pin for pin in required if pin.rsplit("@", 1)[0] not in provided
        )
    if not required:
        return None, ()
    root = settings.path
    package = root / "package.json"
    raw = json.loads(package.read_text(encoding="utf-8")) if package.exists() else {}
    existing = declared_packages(raw)
    if manager is None:
        manager = package_manager(root, raw)
    elif manager not in LOCKFILES:
        raise ValueError("Unsupported package manager")
    if install and manager is None:
        raise ValueError("Multiple lockfiles; select --package-manager explicitly")
    return manager, _missing_packages(root, required, existing)


def _missing_packages(
    root: Path, required: tuple[str, ...], declared: dict
) -> tuple[str, ...]:
    missing = []
    for pin in required:
        name = pin.rsplit("@", 1)[0]
        if name == "nuxt" and name not in declared:
            continue
        if not (root / "node_modules" / name / "package.json").is_file():
            missing.append(name if name in declared else pin)
    return tuple(missing)


def install_dependencies(
    root: Path, manager: str, packages: tuple[str, ...], *, quiet: bool
) -> None:
    environment = FrontendEnvironment(root)
    node = environment.executable("node")
    if node is None:
        raise RuntimeError("Node is missing; Harness never installs Node")
    binary = environment.executable(manager)
    if binary is None:
        raise RuntimeError(f"Install {manager} yourself before installing dependencies")
    arguments = _install_arguments(root, manager, packages)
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
        cwd=root,
        stdin=output,
        stdout=output,
        stderr=output,
        check=True,
        timeout=300,
    )


def _install_arguments(
    root: Path, manager: str, packages: tuple[str, ...]
) -> list[str]:
    additions = [pin for pin in packages if pin.rfind("@") > 0]
    if manager == "npm":
        args = ["--prefix", str(root), "--global=false", "install"]
        return [*args, "--save-dev", "--save-exact", *additions] if additions else args
    return ["add", "-D", "-E", *additions] if additions else ["install"]


def package_manager(root: Path, raw: dict) -> str | None:
    value = raw.get("packageManager", "")
    if not isinstance(value, str):
        raise TypeError("packageManager must be a string")
    declared = value.partition("@")[0]
    found = [name for name, file in LOCKFILES.items() if (root / file).exists()]
    if len(found) > 1:
        return None
    if declared in LOCKFILES:
        return declared
    return found[0] if found else "npm"


def required_packages(settings: ProjectSettings) -> tuple[str, ...]:
    names: set[str] = set()
    for tool in settings.frontend_analyzers:
        names.update(tool_packages(tool, settings))
    packages = tuple(
        f"{name}@{PACKAGE_PINS[name]}" for name in sorted(names - {"nuxt"})
    )
    return (*packages, "nuxt") if "nuxt" in names else packages


def tool_packages(tool: str, project: ProjectSettings) -> set[str]:
    if tool == "prettier":
        return {"prettier"}
    if tool in {"tsc", "vue-tsc"}:
        names = {"typescript"}
        if tool == "vue-tsc":
            names.add(tool)
        if project.allows_nuxt_preparation:
            names.add("nuxt")
        return names
    names = {
        "eslint",
        "eslint-plugin-sonarjs",
    }
    stack = set(project.languages)
    if stack & {"typescript", "vue", "nuxt"}:
        names.update({"typescript", "typescript-eslint"})
    if stack & {"vue", "nuxt"}:
        names.update({"eslint-plugin-vue", "vue-eslint-parser"})
    return names
