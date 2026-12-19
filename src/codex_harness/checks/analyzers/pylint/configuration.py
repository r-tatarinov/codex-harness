from codex_harness.checks.analyzers.option_validation import python_version
from codex_harness.checks.analyzers.tool_config_spec import ToolConfigSpec
from codex_harness.checks.config.parsing import positive_integer

SPEC = ToolConfigSpec(
    rule_keys=frozenset({"enable", "disable"}),
    options={
        "py_version": python_version,
        "max_line_length": positive_integer,
        "max_args": positive_integer,
        "max_branches": positive_integer,
        "max_statements": positive_integer,
        "max_nested_blocks": positive_integer,
    },
)
