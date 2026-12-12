import re
from collections.abc import Set as AbstractSet

from ..config.errors import ConfigurationError
from ..config.parsing import (
    boolean,
    expect_table,
    positive_integer,
    reject_unknown,
    string_list,
)
from ..config.schema import ToolConfig
from .config_schema import ToolConfigSpec

RULE_RE = re.compile(r"(?:[A-Z][A-Z0-9]*|[a-z][a-z0-9-]*)")


def parse_tool(name: str, raw: object, spec: ToolConfigSpec) -> ToolConfig:
    path = f"tools.{name}"
    table = expect_table(raw, path)
    reject_unknown(table, spec.keys, path)
    enabled = boolean(table.get("enabled"), f"{path}.enabled")
    project = boolean(table.get("use_project_config"), f"{path}.use_project_config")
    timeout = positive_integer(table.get("timeout_seconds"), f"{path}.timeout_seconds")
    plugins = string_list(table.get("plugins", []), f"{path}.plugins")
    rules = {
        key: _rules(value, f"{path}.rules.{key}")
        for key, value in _section(table, path, "rules", spec.rule_keys).items()
    }
    limits = {
        key: positive_integer(value, f"{path}.limits.{key}")
        for key, value in _section(table, path, "limits", spec.limit_keys).items()
    }
    options = {
        key: spec.options[key](value, f"{path}.options.{key}")
        for key, value in _section(table, path, "options", spec.options.keys()).items()
    }
    return ToolConfig(name, enabled, project, timeout, plugins, rules, limits, options)


def _section(table: dict, path: str, key: str, allowed: AbstractSet[str]) -> dict:
    section = expect_table(table.get(key, {}), f"{path}.{key}")
    reject_unknown(section, allowed, f"{path}.{key}")
    return section


def _rules(value: object, path: str) -> tuple[str, ...]:
    rules = string_list(value, path)
    for rule in rules:
        if not RULE_RE.fullmatch(rule):
            raise ConfigurationError(f"{path}: invalid rule {rule!r}")
    return rules
