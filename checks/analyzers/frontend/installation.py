import json
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

from ...config.schema import QualityConfig, ToolConfig
from ...projects.schema import ProjectSettings
from .process import NodeProcess


def probe(process: NodeProcess, config: ToolConfig) -> None:
    configuration = replace(config, options={**config.options, "probe": True})
    process.execute(config.name, (), configuration)


def prepare_nuxt(process: NodeProcess, settings: QualityConfig) -> None:
    project = settings.project
    if project is None or not project.prepare_nuxt or "nuxt" not in project.languages:
        return
    tool = settings.tools["vue-tsc"]
    if not tool.enabled or any((project.path / ".nuxt").glob("tsconfig*.json")):
        return
    configuration = replace(
        tool,
        timeout_seconds=project.project_timeout,
        options={**tool.options, "stage": "project"},
    )
    process.execute("vue-tsc", (), configuration)


def install_dependencies(settings: ProjectSettings, manager: str | None) -> None:
    if not set(settings.analyzers) & {"eslint", "prettier", "tsc", "vue-tsc"}:
        return
    if shutil.which("node") is None:
        raise RuntimeError("Node is missing; Harness never installs Node")
    package = settings.path / "package.json"
    raw = json.loads(package.read_text()) if package.exists() else {}
    manager = manager or package_manager(settings.path, raw)
    binary = shutil.which(manager)
    if binary is None:
        raise RuntimeError(f"Install {manager} yourself before installing dependencies")
    existing = {**raw.get("dependencies", {}), **raw.get("devDependencies", {})}
    packages = missing_packages(settings, existing)
    if not packages:
        return
    flags = (
        ["install", "--save-dev", "--save-exact"]
        if manager == "npm"
        else ["add", "--dev", "--exact"]
    )
    subprocess.run(
        [binary, *flags, *packages], cwd=settings.path, check=True, timeout=300
    )


def package_manager(root: Path, raw: dict) -> str:
    declared = raw.get("packageManager", "").split("@")[0]
    found = [
        name
        for filename, name in (
            ("pnpm-lock.yaml", "pnpm"),
            ("yarn.lock", "yarn"),
            ("package-lock.json", "npm"),
        )
        if (root / filename).exists()
    ]
    if declared in {"npm", "pnpm", "yarn"}:
        return declared
    if len(found) > 1:
        raise ValueError("Multiple lockfiles; select --package-manager explicitly")
    return found[0] if found else "npm"


def missing_packages(settings: ProjectSettings, existing: dict) -> list[str]:
    pins = {
        "eslint": "10.16.0",
        "@eslint/js": "10.0.1",
        "typescript-eslint": "8.75.0",
        "eslint-plugin-vue": "10.13.0",
        "vue-eslint-parser": "10.5.1",
        "eslint-plugin-sonarjs": "4.2.3",
        "eslint-config-prettier": "10.2.0",
        "typescript": "6.0.3",
        "vue-tsc": "3.4.1",
        "prettier": "3.10.2",
        "semver": "7.8.6",
    }
    names = {"prettier"} if "prettier" in settings.analyzers else set()
    names.add("semver")
    if "eslint" in settings.analyzers:
        names.update(
            {
                "eslint",
                "@eslint/js",
                "eslint-plugin-sonarjs",
                "eslint-config-prettier",
            }
        )
    typed = bool(set(settings.languages) & {"typescript", "vue", "nuxt"})
    if typed and "eslint" in settings.analyzers:
        names.update({"typescript", "typescript-eslint"})
    if set(settings.analyzers) & {"tsc", "vue-tsc"}:
        names.add("typescript")
    if "vue-tsc" in settings.analyzers:
        names.add("vue-tsc")
    if set(settings.languages) & {"vue", "nuxt"} and "eslint" in settings.analyzers:
        names.update({"eslint-plugin-vue", "vue-eslint-parser"})
    return [f"{name}@{pins[name]}" for name in sorted(names) if name not in existing]
