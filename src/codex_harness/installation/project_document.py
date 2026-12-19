import tomllib

from codex_harness.checks.config.configuration_mapping import ConfigurationMapping
from codex_harness.checks.config.configuration_writer import ConfigurationWriter
from codex_harness.checks.projects.project_configuration import ProjectConfiguration
from codex_harness.checks.projects.project_settings import ProjectSettings


class ProjectDocument:
    CONFIGURATION_WRITER = ConfigurationWriter

    def __init__(
        self, parser: ProjectConfiguration, mapping: ConfigurationMapping
    ) -> None:
        self.parser = parser
        self.mapping = mapping
        self.writer = self.CONFIGURATION_WRITER()

    def text(
        self,
        settings: ProjectSettings,
        previous: str | None = None,
        *,
        global_scope: bool = False,
    ) -> str:
        if (
            previous is not None
            and self.parser.parse_project(
                tomllib.loads(previous), global_scope=global_scope
            )
            == settings
        ):
            return previous
        values = settings.values()
        text = self.writer.project(values)
        if (
            self.parser.parse_project(tomllib.loads(text), global_scope=global_scope)
            != settings
        ):
            raise ValueError("Invalid project settings")
        return text

    def overrides(
        self,
        settings: ProjectSettings,
        inherited: ProjectSettings,
        python: dict,
        previous: str | None,
        choices: dict[str, bool] | None,
    ) -> str | None:
        overrides = self.mapping.differences(settings.values(), inherited.values())
        for key in ("analyzers", "languages"):
            if key in overrides and set(overrides[key]) == set(getattr(inherited, key)):
                del overrides[key]
        prior = tomllib.loads(previous) if previous else {}
        if choices:
            overrides["language_overrides"] = choices
        elif choices is None and prior.get("inherit_global") and "languages" in prior:
            overrides["languages"] = list(settings.languages)
        if overrides.get("rules"):
            overrides["profile"] = settings.profile
        if python:
            overrides["python"] = python
        if not overrides and previous is None:
            return None
        values = {"inherit_global": True, **overrides}
        if prior == {"schema_version": 1, **values}:
            return previous
        return self.writer.project(values)
