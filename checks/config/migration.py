from ..storage import AtomicFile
from .errors import ConfigurationError
from .parsing import parse_toml
from .serialization import dump_config
from .transformations import migrate_legacy_mapping


class ConfigurationMigrator:
    def __init__(self, file: AtomicFile, defaults: dict) -> None:
        self._file = file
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
        parsed = parse_toml(text, self._file.path)
        if "python" not in parsed:
            return text, parsed
        if "schema_version" in parsed or "tools" in parsed:
            raise ConfigurationError(
                "quality.toml mixes legacy [python.*] and versioned [tools.*] settings"
            )
        values = migrate_legacy_mapping(parsed, self._defaults)
        return dump_config(values), values
