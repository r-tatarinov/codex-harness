from codex_harness.checks.analyzers.tool_config_spec import ToolConfigSpec
from codex_harness.checks.config.parsing import positive_integer

from .flake8_plugin_policy import Flake8PluginPolicy

SPEC = ToolConfigSpec(
    rule_keys=frozenset({"select", "ignore"}),
    limit_keys=frozenset({"CFQ001"}),
    options={"max_line_length": positive_integer, "max_complexity": positive_integer},
    plugin_policy=Flake8PluginPolicy(),
)
