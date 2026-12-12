import tomllib
from pathlib import Path

from ..analyzers.catalog import CONFIGURATIONS
from ..projects.files import ProjectLocator
from ..projects.policy import ProjectPolicy
from ..storage import AtomicFile
from .defaults import DEFAULT_CONFIG
from .migration import ConfigurationMigrator
from .schema import QualityConfig
from .transformations import merge
from .validation import ConfigurationValidator


class ConfigurationLoader:
    def __init__(
        self,
        path: Path,
        default_text: str | None = None,
        validator: ConfigurationValidator | None = None,
    ) -> None:
        self._file = AtomicFile(path)
        self._validator = validator or ConfigurationValidator(CONFIGURATIONS)
        self._template = (
            DEFAULT_CONFIG.read_text(encoding="utf-8")
            if default_text is None
            else default_text
        )
        self._defaults = tomllib.loads(self._template)
        self._migrator = ConfigurationMigrator(self._file, self._defaults)

    def load_for(
        self,
        cwd: Path,
        state_root: Path,
        *,
        approved: bool = True,
        read_only: bool = False,
    ) -> QualityConfig:
        root = ProjectLocator(state_root).find(cwd)
        if root is None:
            return self.load(read_only=read_only)
        policy = ProjectPolicy(root, state_root)
        settings = self.load(read_only=read_only, overrides=policy.python_overrides())
        return policy.bind(settings, approved=approved)

    def load(
        self, *, read_only: bool = False, overrides: dict | None = None
    ) -> QualityConfig:
        values = self.merged_values(read_only=read_only)
        return self._validator.validate(
            merge(values, overrides) if overrides else values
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
        return merge(self._defaults, overrides)

    def preview(self, text: str | None) -> tuple[str, QualityConfig]:
        if text is None:
            return self._template, self._validator.validate(self._defaults)
        proposed, values = self._migrator.preview(text)
        return proposed, self._validator.validate(merge(self._defaults, values))
