from codex_harness.checks.analyzers.option_validation import target_version
from codex_harness.checks.analyzers.tool_config_spec import ToolConfigSpec
from codex_harness.checks.config.parsing import boolean, positive_integer


def target_versions(value: object, path: str) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(target_version(item, path) for item in value)
    return (target_version(value, path),)


SPEC = ToolConfigSpec(
    options={
        "line_length": positive_integer,
        "target_version": target_versions,
        "skip_string_normalization": boolean,
        "skip_magic_trailing_comma": boolean,
        "preview": boolean,
        "unstable": boolean,
    }
)
