from importlib.metadata import PackageNotFoundError, entry_points, version

from codex_harness.checks.config.configuration_error import ConfigurationError
from codex_harness.checks.config.tool_config import ToolConfig


class Flake8PluginPolicy:
    def validate(self, config: ToolConfig) -> None:
        prefixes = tuple(entry.name for entry in entry_points(group="flake8.extension"))
        self._check_plugins(config.plugins)
        for group, selectors in config.rules.items():
            for selector in selectors:
                if not selector.startswith(prefixes):
                    raise ConfigurationError(
                        f"tools.flake8.rules.{group}: unknown rule {selector!r}"
                    )

    def _check_plugins(self, plugins: tuple[str, ...]) -> None:
        for plugin in plugins:
            try:
                version(plugin)
            except PackageNotFoundError as exc:
                raise ConfigurationError(
                    f"tools.flake8.plugins: required plugin {plugin!r} is not installed"
                ) from exc
