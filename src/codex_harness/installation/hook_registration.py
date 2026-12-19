import json
import os
from pathlib import Path

from codex_harness.checks.projects.project_settings import (
    FRONTEND_ANALYZERS,
    PYTHON_ANALYZERS,
    ProjectSettings,
)

from .hook_definition import HookDefinition
from .hook_registration_status import HookRegistrationStatus
from .installation_schema import EVENTS


class HookRegistration:
    HOOK_DEFINITION = HookDefinition

    def __init__(
        self, root: Path, scripts: Path, *, global_scope: bool = False
    ) -> None:
        self.root = root
        self.scripts = scripts
        self.definition = self.HOOK_DEFINITION(scripts)
        self.configuration = self.definition.configuration
        self.home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
        self.global_scope = global_scope
        self.target = (self.home if global_scope else root / ".codex") / "hooks.json"

    def inspect(self, settings: ProjectSettings) -> tuple[HookRegistrationStatus, ...]:
        try:
            sources = self.sources()
            return tuple(self._status(sources, settings, event) for event in EVENTS)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            return tuple(
                HookRegistrationStatus(
                    event,
                    self.definition.hook_command(event),
                    0,
                    conflicts=(str(exc),),
                )
                for event in EVENTS
            )

    def changes(
        self,
        settings: ProjectSettings,
        sources: dict[Path, dict],
        *,
        disable: bool,
        inherit: bool = False,
    ) -> dict[str, str]:
        raw = sources.get(self.target, {"hooks": {}})
        hooks = raw["hooks"]
        changed = inherit and self._remove_duplicates(settings, sources, hooks)
        update = self._remove if disable else self._register
        for event in EVENTS:
            status = self._status(sources, settings, event)
            if status.conflicts:
                raise ValueError(f"{event}: {'; '.join(status.conflicts)}")
            changed |= update(sources, hooks, status)
        if changed:
            return {str(self.target): json.dumps(raw, indent=2) + "\n"}
        return {}

    def sources(self) -> dict[Path, dict]:
        sources = {}
        for path in self.configuration.source_paths(
            None if self.global_scope else self.root, self.home
        ):
            if path.parent == self.target.parent and path.resolve() != path:
                raise ValueError(
                    f"Symlinked project configuration is unsupported: {path}"
                )
            if path.exists():
                sources[path] = self.configuration.parse_hook_source(
                    path, path.read_text(encoding="utf-8")
                )
        return sources

    def _remove_duplicates(
        self, settings: ProjectSettings, sources: dict[Path, dict], hooks: dict
    ) -> bool:
        if self.target not in sources:
            return False
        local = {self.target: sources[self.target]}
        inherited = {key: value for key, value in sources.items() if key != self.target}
        changed = False
        for event in EVENTS:
            outer = self._status(inherited, settings, event)
            if outer.registered and (not outer.conflicts):
                status = self._status(local, settings, event)
                changed |= self._remove(sources, hooks, status)
        return changed

    def _status(
        self, sources: dict[Path, dict], settings: ProjectSettings, event: str
    ) -> HookRegistrationStatus:
        if event == "SessionStart":
            return self.definition.hook_status(sources, 10, event, self.target)
        seconds = (
            settings.file_timeout if "ToolUse" in event else settings.project_timeout
        )
        slots = len(settings.analyzers)
        if self.global_scope:
            slots = len(PYTHON_ANALYZERS) + len(FRONTEND_ANALYZERS)
        return self.definition.hook_status(
            sources, seconds * slots + 30, event, self.target
        )

    def _register(
        self, sources: dict[Path, dict], hooks: dict, status: HookRegistrationStatus
    ) -> bool:
        event = status.event
        if status.repairable:
            _, _, handler = next(self.configuration.harness_handlers(hooks, event))
            handler["timeout"] = status.expected_timeout
            return True
        if status.registered:
            return False
        groups = hooks.setdefault(event, [])
        if self.configuration.handler_disabled(
            sources, self.target, event, f"{len(groups)}:0"
        ):
            raise ValueError(f"New {event} hook would be disabled. Review Codex /hooks")
        groups.append(
            self.definition.hook_group(
                event, status.expected_command, status.expected_timeout
            )
        )
        return True

    def _remove(
        self, sources: dict[Path, dict], hooks: dict, status: HookRegistrationStatus
    ) -> bool:
        if not status.registered:
            return False
        event = status.event
        old = self._local_group(hooks, status)
        prefix = f"{self.target}:{self.configuration.event_key(event)}:"
        if any(
            key.startswith(prefix)
            for raw in sources.values()
            for key in raw["hooks"].get("state", {})
        ):
            raise ValueError(f"Review indexed {event} hook state in Codex /hooks")
        hooks[event].remove(old)
        if not hooks[event]:
            del hooks[event]
        return True

    def _local_group(self, hooks: dict, status: HookRegistrationStatus) -> dict:
        event = status.event
        if not status.local or self.target.parent == self.home:
            raise ValueError(f"{event} is inherited; review it in Codex /hooks")
        group = self.definition.hook_group(
            event, status.expected_command, status.timeout or 0
        )
        if group not in hooks[event]:
            raise ValueError(f"Review custom {event} registration in Codex /hooks")
        return hooks[event][hooks[event].index(group)]
