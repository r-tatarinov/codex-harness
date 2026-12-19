from pathlib import Path

from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.configuration_validator import ConfigurationValidator
from codex_harness.checks.config.quality_config import QualityConfig

from .check import Check


class QualityConfigurationInspector:
    CONFIGURATION_VALIDATOR = ConfigurationValidator
    LOADER = ConfigurationLoader

    def __init__(self) -> None:
        self.validator = self.CONFIGURATION_VALIDATOR(CONFIGURATIONS)

    def inspect(
        self, path: Path, *, values: dict | None = None
    ) -> tuple[Check, QualityConfig | None]:
        try:
            if values is None:
                loader = self.LOADER(path, validator=self.validator)
                values = loader.merged_values()
            settings = self.validator.validate(values)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            return (Check("Quality config", "FAIL", f"{path}: {exc}"), None)
        names = (
            ", ".join(tool.name for tool in settings.enabled_tools)
            or "none (NOT_APPLICABLE)"
        )
        message = f"Enabled analyzers: {names}; configuration was not modified"
        return (Check("Quality config", "PASS", message), settings)
