from ...config.parsing import positive_integer
from ..config_schema import ToolConfigSpec
from ..option_validation import python_version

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
