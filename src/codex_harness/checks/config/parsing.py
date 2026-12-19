from .configuration_error import ConfigurationError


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
