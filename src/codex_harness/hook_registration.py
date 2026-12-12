import json
import os
from pathlib import Path

from .checks.projects.schema import (
    FRONTEND_ANALYZERS,
    PYTHON_ANALYZERS,
    ProjectSettings,
)
from .doctor.parsing import event_key, parse_hook_source, source_paths
from .hook_parsing import hook_command, hook_group, hook_status, registered_command
from .installation_schema import EVENTS, HookStatus


class HookRegistration:
    def __init__(
        self, root: Path, scripts: Path, *, global_scope: bool = False
    ) -> None:
        self.root = root
        self.scripts = scripts
        self.home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
        self.global_scope = global_scope
        self.target = (self.home if global_scope else root / ".codex") / "hooks.json"

    def inspect(self, settings: ProjectSettings) -> tuple[HookStatus, ...]:
        try:
            sources = self.sources()
            return tuple(self._status(sources, settings, event) for event in EVENTS)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            return tuple(
                HookStatus(
                    event, hook_command(self.scripts, event), 0, conflicts=(str(exc),)
                )
                for event in EVENTS
            )

    def changes(
        self,
        settings: ProjectSettings,
        sources: dict[Path, dict],
        *,
        disable: bool,
        repair: bool,
        inherit: bool = False,
    ) -> dict[str, str]:
        raw = sources.get(self.target, {"hooks": {}})
        hooks = raw["hooks"]
        changed = inherit and self._remove_duplicates(settings, sources, hooks)
        for event in EVENTS:
            status = self._status(sources, settings, event)
            can_repair = status.repairable and (repair or disable)
            if status.conflicts and not can_repair:
                raise ValueError(f"{event}: {'; '.join(status.conflicts)}")
            if disable:
                changed |= self._remove(sources, hooks, status)
            else:
                changed |= self._register(hooks, status)
        if changed:
            return {str(self.target): json.dumps(raw, indent=2) + "\n"}
        return {}

    def sources(self) -> dict[Path, dict]:
        sources = {}
        for path in source_paths(None if self.global_scope else self.root, self.home):
            if path.parent == self.target.parent and path.resolve() != path:
                raise ValueError(
                    f"Symlinked project configuration is unsupported: {path}"
                )
            if path.exists():
                sources[path] = parse_hook_source(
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
            if outer.registered and not outer.conflicts:
                status = self._status(local, settings, event)
                changed |= self._remove(sources, hooks, status)
        return changed

    def _status(
        self, sources: dict[Path, dict], settings: ProjectSettings, event: str
    ) -> HookStatus:
        seconds = (
            settings.file_timeout if "ToolUse" in event else settings.project_timeout
        )
        slots = len(settings.analyzers)
        if self.global_scope:
            slots = len(PYTHON_ANALYZERS) + len(FRONTEND_ANALYZERS)
        return hook_status(
            sources, self.scripts, seconds * slots + 30, event, self.target
        )

    def _register(self, hooks: dict, status: HookStatus) -> bool:
        if status.registered and not status.repairable:
            return False
        event = status.event
        group = hook_group(event, status.expected_command, status.expected_timeout)
        if not status.registered:
            hooks.setdefault(event, []).append(group)
            return True
        if self.global_scope:
            self._raise_timeout(hooks, status)
        else:
            group = self._local_group(hooks, status)
            group["hooks"][0]["timeout"] = status.expected_timeout
        return True

    def _raise_timeout(self, hooks: dict, status: HookStatus) -> None:
        for group in hooks[status.event]:
            handlers = group["hooks"]
            if len(handlers) == 1 and registered_command(
                handlers[0], status.expected_command
            ):
                handlers[0]["timeout"] = status.expected_timeout
                return
        raise ValueError(f"Review custom {status.event} timeout in Codex /hooks")

    def _remove(
        self, sources: dict[Path, dict], hooks: dict, status: HookStatus
    ) -> bool:
        if not status.registered:
            return False
        event = status.event
        old = self._local_group(hooks, status)
        prefix = f"{self.target}:{event_key(event)}:"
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

    def _local_group(self, hooks: dict, status: HookStatus) -> dict:
        event = status.event
        if not status.local or self.target.parent == self.home:
            raise ValueError(f"{event} is inherited; review it in Codex /hooks")
        group = hook_group(event, status.expected_command, status.timeout or 0)
        if group not in hooks[event]:
            raise ValueError(f"Review custom {event} registration in Codex /hooks")
        return hooks[event][hooks[event].index(group)]
