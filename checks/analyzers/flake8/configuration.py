from ...config.parsing import positive_integer
from ..config_schema import ToolConfigSpec
from .plugin_policy import Flake8PluginPolicy

SPEC = ToolConfigSpec(
    rule_keys=frozenset({"select", "ignore"}),
    limit_keys=frozenset({"CFQ001"}),
    options={"max_line_length": positive_integer, "max_complexity": positive_integer},
    plugin_policy=Flake8PluginPolicy(),
)
