from copy import deepcopy

from .configuration_error import ConfigurationError
from .configuration_table import ConfigurationTable
from .parsing import positive_integer

LEGACY_RUFF_LIMITS = {
    "max_complexity": ("C901", 10),
    "max_branches": ("PLR0912", 12),
    "max_statements": ("PLR0915", 50),
    "max_nested_blocks": ("PLR1702", 4),
}


class ConfigurationMapping:
    CONFIGURATION_TABLE = ConfigurationTable

    def __init__(self) -> None:
        self.table = self.CONFIGURATION_TABLE()

    def merge(self, values: dict, overrides: dict) -> dict:
        merged = values.copy()
        for key, value in overrides.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = self.merge(merged[key], value)
            else:
                merged[key] = value
        return merged

    def migrate(self, values: dict, defaults: dict) -> dict:
        verification, functions, ruff = self._legacy_sections(values)
        defaults = deepcopy(defaults)
        defaults["verification"]["max_attempts"] = positive_integer(
            verification.get("max_attempts", 3), "verification.max_attempts"
        )
        defaults["tools"]["flake8"]["limits"]["CFQ001"] = positive_integer(
            functions.get("max_lines", 80), "python.functions.max_lines"
        )
        for old_name, (code, fallback) in LEGACY_RUFF_LIMITS.items():
            defaults["tools"]["ruff"]["limits"][code] = positive_integer(
                ruff.get(old_name, fallback), f"python.ruff.{old_name}"
            )
        return defaults

    def _legacy_sections(self, values: dict) -> tuple[dict, dict, dict]:
        unknown = set(values) - {"verification", "python"}
        if unknown:
            raise ConfigurationError(f"unknown legacy setting: {min(unknown)}")
        verification = self.table.require(
            values.get("verification", {}), "verification"
        )
        python = self.table.require(values.get("python", {}), "python")
        self.table.reject_unknown(verification, {"max_attempts"}, "verification")
        self.table.reject_unknown(python, {"functions", "ruff"}, "python")
        functions = self.table.require(python.get("functions", {}), "python.functions")
        ruff = self.table.require(python.get("ruff", {}), "python.ruff")
        self.table.reject_unknown(functions, {"max_lines"}, "python.functions")
        self.table.reject_unknown(ruff, set(LEGACY_RUFF_LIMITS), "python.ruff")
        return (verification, functions, ruff)

    def differences(self, values: dict, defaults: dict) -> dict:
        changes = {}
        for key, value in values.items():
            original = defaults.get(key)
            if value == original and type(value) is type(original):
                continue
            if isinstance(value, dict) and isinstance(original, dict):
                value = self.differences(value, original)
                if not value:
                    continue
            changes[key] = value
        return changes
