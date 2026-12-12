import tomllib
from collections.abc import Set as AbstractSet
from pathlib import Path

from .errors import ConfigurationError


def parse_toml(text: str, path: Path) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"cannot parse {path}: {exc}") from exc


def expect_table(value: object, path: str) -> dict:
    if not isinstance(value, dict):
        raise ConfigurationError(f"{path}: expected a TOML table")
    return value


def reject_unknown(table: dict, allowed: AbstractSet[str], path: str) -> None:
    unknown = table.keys() - allowed
    if unknown:
        raise ConfigurationError(f"{path}.{min(unknown)}: unknown parameter")


def positive_integer(value: object, path: str) -> int:
    if type(value) is not int or value < 1:
        raise ConfigurationError(f"{path}: expected an integer >= 1")
    return value


def boolean(value: object, path: str) -> bool:
    if type(value) is not bool:
        raise ConfigurationError(f"{path}: expected boolean")
    return value


def string_list(value: object, path: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ConfigurationError(f"{path}: expected a list of non-empty strings")
    if len(set(value)) != len(value):
        raise ConfigurationError(f"{path}: duplicate values are not allowed")
    return tuple(value)
