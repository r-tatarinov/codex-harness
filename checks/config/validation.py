from collections.abc import Mapping

from ..analyzers.config_schema import ToolConfigSpec
from ..analyzers.configuration import parse_tool
from .errors import ConfigurationError
from .parsing import expect_table, positive_integer, reject_unknown
from .schema import QualityConfig, ToolConfig


class ConfigurationValidator:
    def __init__(self, configurations: Mapping[str, ToolConfigSpec]) -> None:
        self._configurations = configurations

    def validate(self, raw: dict) -> QualityConfig:
        reject_unknown(raw, {"schema_version", "verification", "tools"}, "quality")
        if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
            raise ConfigurationError("schema_version: expected 1")
        verification = expect_table(raw.get("verification"), "verification")
        reject_unknown(verification, {"max_attempts"}, "verification")
        maximum = positive_integer(
            verification.get("max_attempts"), "verification.max_attempts"
        )

        return QualityConfig(maximum, self._tools(raw.get("tools")))

    def _tools(self, raw: object) -> dict[str, ToolConfig]:
        tools = expect_table(raw, "tools")
        self._validate_tool_names(tools)
        parsed = {
            name: parse_tool(name, tools[name], definition)
            for name, definition in self._configurations.items()
        }
        for name, definition in self._configurations.items():
            if definition.plugin_policy:
                definition.plugin_policy.validate(parsed[name])
        return parsed

    def _validate_tool_names(self, tools: dict) -> None:
        unknown = tools.keys() - self._configurations.keys()
        if unknown:
            raise ConfigurationError(f"tools.{min(unknown)}: unknown tool")
        missing = self._configurations.keys() - tools.keys()
        if missing:
            raise ConfigurationError(
                f"tools.{min(missing)}: missing tool configuration"
            )
