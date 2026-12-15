from collections.abc import Mapping

from codex_harness.checks.analyzers.configuration import ToolConfiguration
from codex_harness.checks.config.table import ConfigurationTable

from ..analyzers.config_schema import ToolConfigSpec
from .errors import ConfigurationError
from .parsing import positive_integer
from .schema import QualityConfig, ToolConfig


class ConfigurationValidator:
    def __init__(self, configurations: Mapping[str, ToolConfigSpec]) -> None:
        self.table = ConfigurationTable()
        self._tools_by_name = {
            name: ToolConfiguration(spec) for name, spec in configurations.items()
        }

    def validate(self, raw: dict) -> QualityConfig:
        self.table.reject_unknown(
            raw, {"schema_version", "verification", "tools"}, "quality"
        )
        if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
            raise ConfigurationError("schema_version: expected 1")
        verification = self.table.require(
            raw.get("verification"), "verification", {"max_attempts"}
        )
        maximum = positive_integer(
            verification.get("max_attempts"), "verification.max_attempts"
        )
        return QualityConfig(maximum, self._tools(raw.get("tools")))

    def _tools(self, raw: object) -> dict[str, ToolConfig]:
        tools = self.table.require(raw, "tools")
        self._validate_tool_names(tools)
        parsed = {
            name: parser.parse(name, tools[name])
            for name, parser in self._tools_by_name.items()
        }
        for name, parser in self._tools_by_name.items():
            if policy := parser.spec.plugin_policy:
                policy.validate(parsed[name])
        return parsed

    def _validate_tool_names(self, tools: dict) -> None:
        unknown = tools.keys() - self._tools_by_name.keys()
        if unknown:
            raise ConfigurationError(f"tools.{min(unknown)}: unknown tool")
        missing = self._tools_by_name.keys() - tools.keys()
        if missing:
            raise ConfigurationError(
                f"tools.{min(missing)}: missing tool configuration"
            )
