import tomllib

from codex_harness.checks.atomic_file import AtomicFile

from .configuration_error import ConfigurationError
from .configuration_mapping import ConfigurationMapping
from .configuration_writer import ConfigurationWriter


class ConfigurationMigrator:
    CONFIGURATION_WRITER = ConfigurationWriter

    def __init__(
        self, file: AtomicFile, defaults: dict, mapping: ConfigurationMapping
    ) -> None:
        self._file = file
        self.mapping = mapping
        self.writer = self.CONFIGURATION_WRITER()
        self._defaults = defaults

    def read(self, *, read_only: bool) -> dict:
        try:
            original = self._file.read_text()
        except UnicodeDecodeError as exc:
            raise ConfigurationError(f"cannot parse {self._file.path}: {exc}") from exc
        migrated, values = self.preview(original)
        if not read_only and migrated != original:
            self._file.backup_to(self._file.path.with_name("quality.toml.v0.bak"))
            self._file.write_text(migrated)
        return values

    def preview(self, text: str) -> tuple[str, dict]:
        parsed = self._parse(text)
        if "python" not in parsed:
            return (text, parsed)
        if "schema_version" in parsed or "tools" in parsed:
            raise ConfigurationError(
                "quality.toml mixes legacy [python.*] and versioned [tools.*] settings"
            )
        values = self.mapping.migrate(parsed, self._defaults)
        return (self.writer.dump(values), values)

    def _parse(self, text: str) -> dict:
        try:
            return tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigurationError(f"cannot parse {self._file.path}: {exc}") from exc
