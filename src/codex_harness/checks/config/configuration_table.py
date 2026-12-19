from collections.abc import Set as AbstractSet

from .configuration_error import ConfigurationError


class ConfigurationTable:
    def require(
        self, value: object, path: str, allowed: AbstractSet[str] | None = None
    ) -> dict:
        if not isinstance(value, dict):
            raise ConfigurationError(f"{path}: expected a TOML table")
        if allowed is not None:
            self.reject_unknown(value, allowed, path)
        return value

    @staticmethod
    def reject_unknown(table: dict, allowed: AbstractSet[str], path: str) -> None:
        unknown = table.keys() - allowed
        if unknown:
            raise ConfigurationError(f"{path}.{min(unknown)}: unknown parameter")
