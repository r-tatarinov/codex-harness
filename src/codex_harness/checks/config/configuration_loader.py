import tomllib
from pathlib import Path

from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.projects.project_locator import ProjectLocator
from codex_harness.checks.projects.project_policy import ProjectPolicy

from .configuration_mapping import ConfigurationMapping
from .configuration_migrator import ConfigurationMigrator
from .configuration_validator import ConfigurationValidator
from .defaults import DEFAULT_CONFIG
from .quality_config import QualityConfig


class ConfigurationLoader:
    ATOMIC_FILE = AtomicFile
    CONFIGURATION_MAPPING = ConfigurationMapping
    CONFIGURATION_MIGRATOR = ConfigurationMigrator
    CONFIGURATION_VALIDATOR = ConfigurationValidator
    LOCATOR = ProjectLocator
    POLICY = ProjectPolicy

    def __init__(
        self,
        path: Path,
        default_text: str | None = None,
        validator: ConfigurationValidator | None = None,
    ) -> None:
        self._file = self.ATOMIC_FILE(path)
        self.mapping = self.CONFIGURATION_MAPPING()
        self._validator = validator or self.CONFIGURATION_VALIDATOR(CONFIGURATIONS)
        self._template = (
            DEFAULT_CONFIG.read_text(encoding="utf-8")
            if default_text is None
            else default_text
        )
        self._defaults = tomllib.loads(self._template)
        self._migrator = self.CONFIGURATION_MIGRATOR(
            self._file, self._defaults, self.mapping
        )

    def load_for(
        self,
        cwd: Path,
        state_root: Path,
        *,
        approved: bool = True,
        read_only: bool = False,
    ) -> QualityConfig:
        locator = self.LOCATOR(state_root)
        root = locator.find(cwd)
        if root is None:
            return self.load(read_only=read_only)
        policy = self.POLICY(root, state_root)
        settings = self.load(read_only=read_only, overrides=policy.python_overrides())
        return policy.bind(settings, approved=approved)

    def load(
        self, *, read_only: bool = False, overrides: dict | None = None
    ) -> QualityConfig:
        values = self.merged_values(read_only=read_only)
        return self._validator.validate(
            self.mapping.merge(values, overrides) if overrides else values
        )

    def merged_values(self, *, read_only: bool = True) -> dict:
        if not read_only and not self._file.path.exists():
            self._file.path.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(self._template, exclusive=True)
        try:
            overrides = self._migrator.read(read_only=read_only)
        except FileNotFoundError:
            if not read_only:
                raise
            return self._defaults
        return self.mapping.merge(self._defaults, overrides)

    def preview(self, text: str | None) -> tuple[str, QualityConfig]:
        if text is None:
            return self._template, self._validator.validate(self._defaults)
        proposed, values = self._migrator.preview(text)
        return proposed, self._validator.validate(
            self.mapping.merge(self._defaults, values)
        )
