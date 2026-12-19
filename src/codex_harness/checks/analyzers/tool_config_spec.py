from collections.abc import Callable
from dataclasses import dataclass

from .analyzer_configuration_policy import AnalyzerConfigurationPolicy


@dataclass(frozen=True)
class ToolConfigSpec:
    options: dict[str, Callable[[object, str], object]]
    rule_keys: frozenset[str] = frozenset()
    limit_keys: frozenset[str] = frozenset()
    plugin_policy: AnalyzerConfigurationPolicy | None = None

    @property
    def keys(self) -> set[str]:
        keys = {
            "enabled",
            "use_project_config",
            "timeout_seconds",
            "rules",
            "limits",
            "options",
        }
        if self.plugin_policy:
            keys.add("plugins")
        return keys
