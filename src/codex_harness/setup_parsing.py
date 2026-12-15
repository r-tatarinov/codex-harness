import tomllib
from difflib import unified_diff
from pathlib import Path

from codex_harness.checks.projects.parsing import ProjectConfiguration
from codex_harness.hook_parsing import HookDefinition

from .checks.config.serialization import ConfigurationWriter
from .checks.config.transformations import ConfigurationMapping
from .checks.projects.schema import ProjectSettings


class ProjectDocument:
    def __init__(
        self, parser: ProjectConfiguration, mapping: ConfigurationMapping
    ) -> None:
        self.parser = parser
        self.mapping = mapping
        self.writer = ConfigurationWriter()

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


class ConfigurationChanges:
    def __init__(self, hooks: HookDefinition) -> None:
        self.hooks = hooks

    def diffs(
        self, previous: dict[str, str | None], changes: dict[str, str]
    ) -> dict[str, str]:
        diffs = {}
        for name, new in changes.items():
            old = previous[name] or ""
            if Path(name).name == "hooks.json":
                old, new = (
                    self.hooks.visible_hooks(old),
                    self.hooks.visible_hooks(new),
                )
            diffs[name] = "".join(
                unified_diff(
                    old.splitlines(True),
                    new.splitlines(True),
                    fromfile=name,
                    tofile=name,
                )
            )
        return diffs
