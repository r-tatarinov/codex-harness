import configparser
import json
import tomllib
from pathlib import Path

from codex_harness.checks.config.quality_config import QualityConfig


class ConfigurationSafety:
    EXTERNAL_OPTIONS = frozenset(
        {
            "init-hook",
            "load-plugins",
            "plugins",
            "extend",
            "extends",
            "references",
            "mypy-path",
            "python-executable",
            "source-roots",
            "extension-pkg-allow-list",
            "extension-pkg-whitelist",
            "unsafe-load-any-extension",
            "enable-all-extensions",
            "custom-typeshed-dir",
            "src",
            "namespace-packages",
            "flake8:local-plugins",
            "typeroots",
            "baseurl",
            "paths",
            "rootdirs",
        }
    )

    def __init__(self, settings: QualityConfig, frontend: bool) -> None:
        self.frontend = frontend
        self.configured = {
            tool.name for tool in settings.enabled_tools if tool.use_project_config
        }

    def reusable(self, path: Path, data: bytes) -> bool:
        if not self.frontend and not self.configured:
            return True
        if path.name in {".pylintrc", "pylintrc", "pylintrc.toml", ".pylintrc.toml"}:
            return "pylint" not in self.configured
        if path.name in {"mypy", "mypy.ini", ".mypy.ini"} or (
            path.name == "config" and path.parent.name == "mypy"
        ):
            return "mypy" not in self.configured
        if path.name.startswith(
            ("eslint.config.", ".eslintrc.", "nuxt.config.", "prettier.config.")
        ):
            return False
        if path.suffix == ".toml" or path.name in {".black", "black"}:
            return self._toml_configuration(data)
        if path.suffix == ".json":
            return self._safe_values(json.loads(data))
        if path.suffix in {".jsonc", ".yaml", ".yml", ".js", ".cjs", ".mjs"}:
            return False
        if path.name in {".flake8", "setup.cfg", "tox.ini"}:
            return self._ini_configuration(data)
        return path.name != ".prettierrc"

    def _toml_configuration(self, data: bytes) -> bool:
        values = tomllib.loads(data.decode("utf-8"))
        tools = values.get("tool", {})
        if not isinstance(tools, dict):
            return False
        selected = {name: tools[name] for name in self.configured if name in tools}
        if "pylint" in selected or "mypy" in selected:
            return False
        return self._safe_values(selected if "tool" in values else values)

    def _ini_configuration(self, data: bytes) -> bool:
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(data.decode("utf-8"))
        except configparser.Error:
            return False
        for name in ("mypy", "pylint"):
            if name in self.configured and any(
                section.lower().startswith(name) for section in parser.sections()
            ):
                return False
        if "flake8" not in self.configured:
            return True
        return all(
            self._safe_values({section: dict(parser[section])})
            for section in parser.sections()
            if section.startswith("flake8")
        )

    def _safe_values(self, value: object) -> bool:
        if isinstance(value, dict):
            return all(
                key.replace("_", "-").lower() not in self.EXTERNAL_OPTIONS
                and not (key == "prettier" and isinstance(item, str))
                and self._safe_values(item)
                for key, item in value.items()
            )
        if isinstance(value, list):
            return all(self._safe_values(item) for item in value)
        return True
