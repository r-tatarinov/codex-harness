from ...config.errors import ConfigurationError
from ...config.parsing import boolean
from ..config_schema import ToolConfigSpec
from ..option_validation import python_version

FOLLOW_IMPORTS = ("normal", "silent", "skip", "error")
NEGATIVE_FLAGS = {
    "check_untyped_defs": "--no-check-untyped-defs",
    "disallow_untyped_defs": "--allow-untyped-defs",
    "disallow_incomplete_defs": "--allow-incomplete-defs",
    "warn_return_any": "--no-warn-return-any",
    "warn_unused_ignores": "--no-warn-unused-ignores",
}


def follow_imports(value: object, path: str) -> str:
    if not isinstance(value, str) or value not in FOLLOW_IMPORTS:
        raise ConfigurationError(f"{path}: invalid value")
    return value


SPEC = ToolConfigSpec(
    rule_keys=frozenset({"enable_error_code", "disable_error_code"}),
    options={
        "python_version": python_version,
        "follow_imports": follow_imports,
        "strict": boolean,
        "ignore_missing_imports": boolean,
        **dict.fromkeys(NEGATIVE_FLAGS, boolean),
    },
)
