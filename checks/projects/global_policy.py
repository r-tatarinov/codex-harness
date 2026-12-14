import hashlib
import json
import os
import tomllib
from contextlib import suppress
from pathlib import Path

from ..config.parsing import expect_table
from ..storage import AtomicFile
from .parsing import parse_project, policy_identity, project_values, selected_analyzers
from .schema import (
    FRONTEND_ANALYZERS,
    LANGUAGES,
    LEGACY_POLICY_VERSIONS,
    ProjectSettings,
)


class GlobalPolicy:
    def __init__(self, state_root: Path) -> None:
        self.path = state_root / "config/global.toml"
        self.quality = state_root / "config/quality.toml"
        self._approval = AtomicFile(state_root / "global.json")
        self.home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()

    @property
    def enabled(self) -> bool:
        return self.path.exists() or self._approval.path.exists()

    def initial(self, root: Path, python: dict, *, frontend: bool) -> ProjectSettings:
        if self.path.is_file():
            return self.load(root)
        enabled = [key for key, tool in python["tools"].items() if tool["enabled"]]
        if frontend:
            enabled.extend(FRONTEND_ANALYZERS)
        return ProjectSettings(
            str(root),
            languages=LANGUAGES,
            analyzers=tuple(enabled) or selected_analyzers(("python",)),
        )

    def resolve(
        self,
        root: Path,
        overrides: dict,
        detected: tuple[str, ...],
    ) -> ProjectSettings:
        defaults = self.load(root)
        languages = overrides.get("languages", detected)
        if not isinstance(languages, (list, tuple)) or not languages:
            raise ValueError("Select at least one project language")
        values = project_values(defaults)
        values["languages"] = list(languages)
        values["analyzers"] = list(selected_analyzers(languages, defaults.analyzers))
        values.update(overrides)
        if values["profile"] == "custom":
            values["rules"] = defaults.rules | values["rules"]
        elif "rules" not in overrides:
            values["rules"] = {}
        values["limits"] = defaults.limits | values["limits"]
        return parse_project(root, {"schema_version": 1, **values})

    def load(self, root: Path) -> ProjectSettings:
        if self.path.resolve() != self.path:
            raise ValueError("Symlinked global configuration is unsupported")
        raw = tomllib.loads(self.path.read_text(encoding="utf-8"))
        return parse_project(root, raw, global_scope=True)

    def approve(self, expected: str) -> None:
        if self.identity() != expected:
            raise ValueError("Global policy changed after preview; inspect it again")
        approval = {"identity": expected}
        path = self._approval.path
        with suppress(FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
            if (
                path.is_file()
                and not path.is_symlink()
                and self._approval.read_json() == approval
            ):
                return
        self._approval.write_json(approval)

    def verify(self) -> str:
        values = self._fingerprints()
        identity = policy_identity(values)
        if self._approval.path.is_file():
            approved = self._approval.read_json()
            if approved == {"identity": identity}:
                return identity
            for version in LEGACY_POLICY_VERSIONS:
                if approved == {"identity": policy_identity([version, *values])}:
                    return identity
        raise ValueError(
            "Global policy changed. Review Global settings or run codex-harness init --global"
        )

    def identity(self, proposed: dict[Path, bytes] | None = None) -> str:
        return policy_identity(self._fingerprints(proposed))

    def _fingerprints(
        self, proposed: dict[Path, bytes] | None = None
    ) -> list[str | None]:
        pending = proposed or {}
        inputs: list[str | None] = []
        for path in (self.path, self.quality, self.home / "hooks.json"):
            if path not in pending and not path.exists():
                inputs.append(None)
                continue
            content = pending[path] if path in pending else path.read_bytes()
            inputs.append(hashlib.sha256(content).hexdigest())
        return inputs

    def trusted_root(self, cwd: Path) -> Path | None:
        projects = self.projects()
        for root in (cwd, *cwd.parents):
            entry = projects.get(str(root))
            if isinstance(entry, dict):
                if (
                    self.project_directory(root)
                    and entry.get("trust_level") == "trusted"
                ):
                    return root
                return None
        return None

    def project_directory(self, root: Path) -> bool:
        return root != root.parent and root not in {Path.home().resolve(), self.home}

    def projects(self) -> dict:
        path = self.home / "config.toml"
        if not path.is_file():
            return {}
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
        return expect_table(raw.get("projects", {}), "projects")
