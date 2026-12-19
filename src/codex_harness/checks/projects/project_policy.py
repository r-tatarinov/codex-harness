import hashlib
import os
import tomllib
from dataclasses import asdict, replace
from importlib.resources import files
from pathlib import Path

from codex_harness.checks.analyzers.frontend.frontend_dependencies import (
    FrontendDependencies,
)
from codex_harness.checks.analyzers.frontend_catalog import FrontendCatalog
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.defaults import DEFAULT_CONFIG
from codex_harness.checks.config.quality_config import QualityConfig

from .global_policy import GlobalPolicy
from .project_configuration import ProjectConfiguration
from .project_files import ProjectFiles
from .project_settings import LEGACY_POLICY_VERSIONS, ProjectSettings
from .stack_detector import StackDetector


class ProjectPolicy:
    ATOMIC_FILE = AtomicFile
    GLOBAL_POLICY = GlobalPolicy
    PROJECT_CONFIGURATION = ProjectConfiguration
    STACK_DETECTOR = StackDetector
    DEPENDENCIES = FrontendDependencies
    CATALOG = FrontendCatalog
    FILES = ProjectFiles

    def __init__(self, root: Path, state_root: Path) -> None:
        self.root = root.resolve()
        self.state_root = state_root
        self.defaults = self.GLOBAL_POLICY(state_root)
        self.configuration = self.defaults.quality
        self.project_config = self.root / ".codex/harness.toml"
        self.parser = self.PROJECT_CONFIGURATION(self.root)
        self.detector = self.STACK_DETECTOR()
        self._approval = self.ATOMIC_FILE(self.parser.approval_path(state_root))

    def bind(self, original: QualityConfig, *, approved: bool = True) -> QualityConfig:
        project = self.load()
        identity = self.verify(project) if approved else self.identity(project)
        return replace(self.configure(original, project), policy_identity=identity)

    def approve(self, expected: str) -> None:
        actual = self.identity(self.load())
        if expected != actual:
            raise ValueError("Policy changed after preview; inspect it again")
        if self.defaults.enabled:
            self.defaults.verify()
        if not self.project_config.exists():
            return
        self._approval.path.parent.mkdir(parents=True, exist_ok=True)
        self._approval.write_json({"root": str(self.root), "identity": actual})

    def verify(self, settings: ProjectSettings, expected: str | None = None) -> str:
        values = self._identity_values(settings)
        actual = self.parser.policy_identity(values)
        if self.project_config.exists() or self._approval.path.exists():
            self.verify_approval(actual, values)
        actual = self._execution_identity(settings, actual)
        if expected is not None and actual != expected:
            raise ValueError("Policy changed during analysis; start a new request")
        return actual

    def _execution_identity(self, settings: ProjectSettings, approved: str) -> str:
        inputs: list[object] = [approved, DEFAULT_CONFIG.read_text()]
        if "prettier" in settings.frontend_analyzers:
            project_files = self.FILES(settings)
            inputs.extend(project_files.formatting_inputs().items())
        if self.defaults.enabled:
            inputs.extend((self.defaults.verify(), asdict(settings)))
        if settings.frontend_analyzers:
            profile = "recommended" if settings.profile == "recommended" else "strict"
            inputs.append(
                files("codex_harness.quality")
                .joinpath(f"{profile}-rules.json")
                .read_text()
            )
            dependencies = self.DEPENDENCIES(settings)
            environment = dependencies.environment
            if any(
                environment.resolve(dependencies.tool_packages(name))
                == environment.shared
                for name in settings.frontend_analyzers
            ):
                inputs.append(self._manifests(environment.shared))
        return self.parser.policy_identity(inputs)

    def verify_approval(self, actual: str, values: dict[str, object]) -> None:
        try:
            approved = self._approval.read_json()
        except FileNotFoundError as exc:
            raise ValueError("Project policy requires explicit approval") from exc
        if approved == {"root": str(self.root), "identity": actual}:
            return
        for version in LEGACY_POLICY_VERSIONS:
            legacy = self.parser.policy_identity(values | {"harness_version": version})
            if approved == {"root": str(self.root), "identity": legacy}:
                return
        raise ValueError(
            "Project policy changed; run codex-harness policy and approve its digest"
        )

    def python_overrides(self) -> dict:
        return self.local_values().get("python", {})

    def load(
        self, detected: tuple[str, ...] = (), *, overrides: dict | None = None
    ) -> ProjectSettings:
        raw = self.local_values()
        if raw and raw.get("inherit_global") is not True:
            return self.parser.parse_project(raw | (overrides or {}))
        if not self.defaults.enabled:
            raise ValueError("Global settings are not configured")
        if raw and "schema_version" not in raw:
            raise ValueError("Project schema_version must be 1")
        raw.pop("inherit_global", None)
        raw.pop("python", None)
        if overrides and "languages" in overrides:
            raw.pop("language_overrides", None)
        values = raw | (overrides or {})
        if not detected and "languages" not in values:
            detected = self.detector.detect(self.root)
        return self.defaults.resolve(self.root, values, detected)

    def identity(
        self, settings: ProjectSettings, *, proposed: dict[Path, bytes] | None = None
    ) -> str:
        return self.parser.policy_identity(
            self._identity_values(settings, proposed=proposed)
        )

    def _identity_values(
        self, settings: ProjectSettings, *, proposed: dict[Path, bytes] | None = None
    ) -> dict[str, object]:
        pending = dict(proposed or {})
        local = (
            tomllib.loads(pending[self.project_config].decode())
            if self.project_config in pending
            else self.local_values()
        )
        inherited = not local or local.get("inherit_global") is True
        configuration = pending.pop(self.configuration, None)
        files = self.FILES(settings)
        value: dict[str, object] = {
            "settings": local if inherited else asdict(settings),
            "inputs": files.policy_inputs(pending),
            "dependencies": self._dependencies(settings),
        }
        if not inherited:
            if configuration is None and self.configuration.exists():
                configuration = self.configuration.read_bytes()
            value["python_configuration"] = (
                hashlib.sha256(configuration).hexdigest()
                if configuration is not None
                else None
            )
        return value

    def local_values(self) -> dict:
        if self.project_config.resolve() != self.project_config:
            raise ValueError(
                f"Symlinked project configuration is unsupported: {self.project_config}"
            )
        if not self.project_config.exists() and (not self._approval.path.exists()):
            return {}
        data = tomllib.loads(self.project_config.read_text(encoding="utf-8"))
        if not data:
            raise ValueError("Empty project configuration")
        if "python" in data:
            self.parser.table.require(data["python"], "python")
        return data

    def _dependencies(self, settings: ProjectSettings) -> dict[str, str]:
        if not settings.frontend_analyzers:
            return {}
        for name in ("node_modules", ".nuxt"):
            if not (self.root / name).resolve().is_relative_to(self.root):
                raise ValueError(f"{name} must be inside the project root")
        if (self.root / ".pnp.cjs").exists():
            raise ValueError("Yarn PnP is not supported; use node_modules")
        return self._manifests(self.root)

    def _manifests(self, root: Path) -> dict[str, str]:
        manifests = {}
        for parent, _, names in os.walk(root / "node_modules", followlinks=False):
            if "package.json" not in names:
                continue
            path = Path(parent) / "package.json"
            if path.is_file():
                manifests[str(path.relative_to(root))] = hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
        return manifests

    def configure(
        self, original: QualityConfig, project: ProjectSettings
    ) -> QualityConfig:
        if project.path != self.root:
            raise ValueError("Invalid project root")
        active = project.active_analyzers
        tools = {
            name: replace(tool, enabled=name in active)
            for name, tool in original.tools.items()
        }
        project_eslint = "eslint" in project.frontend_analyzers and any(
            self.root.glob("eslint.config.*")
        )
        catalog = self.CATALOG(project)
        tools.update(catalog.tools(project_eslint=project_eslint))
        return replace(original, tools=tools, project=project, policy_identity="")
