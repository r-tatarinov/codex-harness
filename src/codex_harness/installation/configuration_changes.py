from difflib import unified_diff
from pathlib import Path

from .hook_definition import HookDefinition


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
