import re
from collections.abc import Set as AbstractSet

from codex_harness.checks.config.configuration_error import ConfigurationError
from codex_harness.checks.config.configuration_table import ConfigurationTable
from codex_harness.checks.config.parsing import boolean, positive_integer, string_list
from codex_harness.checks.config.tool_config import ToolConfig

from .tool_config_spec import ToolConfigSpec

RULE_RE = re.compile("(?:[A-Z][A-Z0-9]*|[a-z][a-z0-9-]*)")


class ToolConfiguration:
    CONFIGURATION_TABLE = ConfigurationTable

    def __init__(self, spec: ToolConfigSpec) -> None:
        self.spec = spec
        self.table = self.CONFIGURATION_TABLE()

    def parse(self, name: str, raw: object) -> ToolConfig:
        path = f"tools.{name}"
        table = self.table.require(raw, path, self.spec.keys)
        enabled = boolean(table.get("enabled"), f"{path}.enabled")
        project = boolean(table.get("use_project_config"), f"{path}.use_project_config")
        timeout = positive_integer(
            table.get("timeout_seconds"), f"{path}.timeout_seconds"
        )
        plugins = string_list(table.get("plugins", []), f"{path}.plugins")
        rules = {
            key: self._rules(value, f"{path}.rules.{key}")
            for key, value in self._section(
                table, path, "rules", self.spec.rule_keys
            ).items()
        }
        limits = {
            key: positive_integer(value, f"{path}.limits.{key}")
            for key, value in self._section(
                table, path, "limits", self.spec.limit_keys
            ).items()
        }
        options = {
            key: self.spec.options[key](value, f"{path}.options.{key}")
            for key, value in self._section(
                table, path, "options", self.spec.options.keys()
            ).items()
        }
        return ToolConfig(
            name, enabled, project, timeout, plugins, rules, limits, options
        )

    def _section(
        self, table: dict, path: str, key: str, allowed: AbstractSet[str]
    ) -> dict:
        return self.table.require(table.get(key, {}), f"{path}.{key}", allowed)

    @staticmethod
    def _rules(value: object, path: str) -> tuple[str, ...]:
        rules = string_list(value, path)
        for rule in rules:
            if not RULE_RE.fullmatch(rule):
                raise ConfigurationError(f"{path}: invalid rule {rule!r}")
        return rules
