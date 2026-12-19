import hashlib
import json
import os
import tomllib
from contextlib import suppress
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.configuration_table import ConfigurationTable
from codex_harness.checks.config.parsing import boolean, string_list

from .project_configuration import ProjectConfiguration
from .project_settings import (
    FRONTEND_ANALYZERS,
    LANGUAGES,
    LEGACY_POLICY_VERSIONS,
    ProjectSettings,
)


class GlobalPolicy:
    ATOMIC_FILE = AtomicFile
    CONFIGURATION_TABLE = ConfigurationTable
    PROJECT = ProjectConfiguration

    def __init__(self, state_root: Path) -> None:
        self.table = self.CONFIGURATION_TABLE()
        self.path = state_root / "config/global.toml"
        self.quality = state_root / "config/quality.toml"
        self._approval = self.ATOMIC_FILE(state_root / "global.json")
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
            analyzers=tuple(enabled) or ProjectSettings.selected_analyzers(("python",)),
        )

    def resolve(
        self, root: Path, overrides: dict, detected: tuple[str, ...]
    ) -> ProjectSettings:
        defaults = self.load(root)
        values = defaults.values() | overrides
        choices = values.pop("language_overrides", {})
        if "languages" in overrides:
            if "language_overrides" in overrides:
                raise ValueError("Choose fixed languages or language overrides")
            languages = string_list(overrides["languages"], "languages")
            if not languages:
                raise ValueError("Select at least one project language")
        else:
            languages = self._languages(defaults.languages, detected, choices)
        values["languages"] = list(languages)
        if "analyzers" not in overrides:
            values["analyzers"] = list(
                ProjectSettings.selected_analyzers(languages, defaults.analyzers)
            )
        if values["profile"] == "custom":
            values["rules"] = defaults.rules | values["rules"]
        elif "rules" not in overrides:
            values["rules"] = {}
        values["limits"] = defaults.limits | values["limits"]
        configuration = self.PROJECT(root)
        return configuration.parse_project({"schema_version": 1, **values})

    def _languages(
        self, allowed: tuple[str, ...], detected: tuple[str, ...], choices: dict
    ) -> tuple[str, ...]:
        self.table.require(choices, "language_overrides", set(LANGUAGES))
        for key, value in choices.items():
            boolean(value, f"language_overrides.{key}")
        enabled = [name for name in detected if choices.get(name, name in allowed)]
        enabled.extend(
            name for name in LANGUAGES if choices.get(name) and name not in detected
        )
        return tuple(enabled)

    def load(self, root: Path) -> ProjectSettings:
        if self.path.resolve() != self.path:
            raise ValueError("Symlinked global configuration is unsupported")
        raw = tomllib.loads(self.path.read_text(encoding="utf-8"))
        configuration = self.PROJECT(root)
        return configuration.parse_project(raw, global_scope=True)

    def approve(self, expected: str) -> None:
        if self.identity() != expected:
            raise ValueError("Global policy changed after preview; inspect it again")
        approval = {"identity": expected}
        path = self._approval.path
        with suppress(FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
            if (
                path.is_file()
                and (not path.is_symlink())
                and (self._approval.read_json() == approval)
            ):
                return
        self._approval.write_json(approval)

    def verify(self) -> str:
        values = self._fingerprints()
        identity = self.PROJECT.policy_identity(values)
        if self._approval.path.is_file():
            approved = self._approval.read_json()
            if approved == {"identity": identity}:
                return identity
            for version in LEGACY_POLICY_VERSIONS:
                if approved == {
                    "identity": self.PROJECT.policy_identity([version, *values])
                }:
                    return identity
        raise ValueError(
            "Global policy changed. Review Global settings or run codex-harness init --global"
        )

    def identity(self, proposed: dict[Path, bytes] | None = None) -> str:
        return self.PROJECT.policy_identity(self._fingerprints(proposed))

    def _fingerprints(
        self, proposed: dict[Path, bytes] | None = None
    ) -> list[str | None]:
        pending = proposed or {}
        inputs: list[str | None] = []
        for path in (self.path, self.quality, self.home / "hooks.json"):
            if path not in pending and (not path.exists()):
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
        return self.table.require(raw.get("projects", {}), "projects")
