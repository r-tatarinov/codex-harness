import re

from codex_harness.checks.config.configuration_error import ConfigurationError


def python_version(value: object, path: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"3\.\d+", value):
        raise ConfigurationError(f"{path}: invalid Python version")
    return value


def target_version(value: object, path: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"py3\d+", value):
        raise ConfigurationError(f"{path}: invalid Python target")
    return value
