import hashlib
import importlib.metadata
import json
import tomllib
from dataclasses import asdict, replace
from pathlib import Path

from ..config.schema import QualityConfig, ToolConfig
from ..storage import AtomicFile
from .files import ProjectFiles
from .parsing import parse_project
from .schema import ProjectSettings


class ProjectPolicy:
    def __init__(self, root: Path, state_root: Path) -> None:
        self.root = root.resolve()
        self._configuration = state_root / "config/quality.toml"
        key = hashlib.sha256(str(self.root).encode()).hexdigest()
        self._approval = AtomicFile(state_root / "projects" / f"{key}.json")

    def load(self) -> ProjectSettings:
        path = self.root / ".codex/harness.toml"
        return parse_project(self.root, tomllib.loads(path.read_text(encoding="utf-8")))

    def identity(self, settings: ProjectSettings) -> str:
        dependencies = {}
        if set(settings.analyzers) & {"eslint", "prettier", "tsc", "vue-tsc"}:
            if (self.root / ".pnp.cjs").exists():
                raise ValueError("Yarn PnP is not supported; use node_modules")
            for path in (self.root / "node_modules").glob("**/package.json"):
                if path.is_file():
                    dependencies[str(path.relative_to(self.root))] = hashlib.sha256(
                        path.read_bytes()
                    ).hexdigest()
        value = {
            "harness_version": importlib.metadata.version("codex-harness"),
            "python_configuration": (
                hashlib.sha256(self._configuration.read_bytes()).hexdigest()
                if self._configuration.exists()
                else None
            ),
            "settings": asdict(settings),
            "inputs": ProjectFiles(settings).policy_inputs(),
            "dependencies": dependencies,
        }
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    def approve(self, expected: str) -> None:
        actual = self.identity(self.load())
        if expected != actual:
            raise ValueError("Policy changed after preview; inspect it again")
        self._approval.path.parent.mkdir(parents=True, exist_ok=True)
        self._approval.write_json({"root": str(self.root), "identity": actual})

    def verify(self, settings: ProjectSettings) -> str:
        actual = self.identity(settings)
        try:
            approved = self._approval.read_json()
        except FileNotFoundError as exc:
            raise ValueError("Project policy requires explicit approval") from exc
        if approved != {"root": str(self.root), "identity": actual}:
            raise ValueError(
                "Project policy changed; run codex-harness policy and approve its digest"
            )
        return actual

    def bind(self, original: QualityConfig, *, approved: bool = True) -> QualityConfig:
        project = self.load()
        identity = self.verify(project) if approved else self.identity(project)
        tools = {
            name: replace(tool, enabled=name in project.analyzers)
            for name, tool in original.tools.items()
        }
        for name in ("eslint", "prettier", "tsc", "vue-tsc"):
            tools[name] = ToolConfig(
                name,
                name in project.analyzers,
                True,
                project.file_timeout,
                (),
                {},
                {},
                {
                    "root": project.root,
                    "profile": project.profile,
                    "languages": project.languages,
                    "stage": "file",
                    "project_eslint": any(project.path.glob("eslint.config.*")),
                    "prepare_nuxt": project.prepare_nuxt,
                    "project_timeout": project.project_timeout,
                    "rules_json": json.dumps(project.rules),
                    "limits_json": json.dumps(project.limits),
                },
            )
        return replace(original, tools=tools, project=project, policy_identity=identity)
