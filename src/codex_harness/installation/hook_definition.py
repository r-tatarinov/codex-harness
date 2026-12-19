import json
import os
import shlex
import subprocess
from pathlib import Path

from codex_harness.doctor.hook_configuration import HookConfiguration

from .hook_registration_status import HookRegistrationStatus
from .installation_schema import EVENTS


class HookDefinition:
    HOOK_CONFIGURATION = HookConfiguration

    def __init__(self, scripts: Path) -> None:
        self.scripts = scripts
        self.configuration = self.HOOK_CONFIGURATION()

    def hook_status(
        self, sources: dict[Path, dict], minimum: int, event: str, target: Path
    ) -> HookRegistrationStatus:
        command = self.hook_command(event)
        found, errors = self.configuration.existing_handlers(sources, event)
        if not found:
            return HookRegistrationStatus(
                event, command, minimum, conflicts=tuple(errors)
            )
        if len(found) > 1:
            errors.append(f"Duplicate {event} Harness hooks; resolve them before init")
        source, group, handler = found[0]
        local = source == target
        actual = self.registered_command(handler, command)
        if actual is None:
            errors.append(
                f"Existing {event} uses another Harness installation; update it explicitly"
            )
        timeout = handler.get("timeout", 600)
        if type(timeout) not in (int, float):
            timeout = None
        too_short = timeout is not None and timeout < minimum
        repairable = too_short and local and (not errors) and (len(group["hooks"]) == 1)
        if too_short and (not repairable):
            errors.append(
                f"Existing {event} timeout in {source} must be at least {minimum} seconds"
            )
        return HookRegistrationStatus(
            event,
            command,
            minimum,
            actual,
            timeout,
            registered=True,
            local=local,
            conflicts=tuple(errors),
            repairable=repairable,
            sources=tuple(dict.fromkeys((str(path) for path, _, _ in found))),
        )

    def visible_hooks(self, text: str) -> str:
        if not text:
            return ""
        hooks = json.loads(text).get("hooks", {})
        visible = {}
        for event in EVENTS:
            expected = self.hook_command(event)
            for group in hooks.get(event, []):
                handlers = group["hooks"]
                if len(handlers) != 1:
                    continue
                handler = handlers[0]
                if self.registered_command(handler, expected):
                    visible[event] = [
                        self.hook_group(event, expected, handler.get("timeout", 600))
                    ]
        return json.dumps({"hooks": visible}, indent=2) + "\n"

    def hook_command(self, event: str) -> str:
        stage = (
            "pre"
            if event in {"PreToolUse", "UserPromptSubmit", "SessionStart"}
            else "post"
        )
        suffix = ".exe" if os.name == "nt" else ""
        command = str(self.scripts / f"codex-harness-{stage}-tool{suffix}")
        return (
            subprocess.list2cmdline([command])
            if os.name == "nt"
            else shlex.quote(command)
        )

    def registered_command(self, handler: dict, expected: str) -> str | None:
        raw = self.configuration.effective_command(handler)
        if not isinstance(raw, str):
            return None
        try:
            actual = self.configuration.command_tokens(raw)
        except ValueError:
            return None
        return raw if actual == self.configuration.command_tokens(expected) else None

    @staticmethod
    def hook_group(event: str, command: str, timeout: float) -> dict:
        group: dict = {
            "hooks": [{"type": "command", "command": command, "timeout": timeout}]
        }
        if "ToolUse" in event:
            group["matcher"] = "^apply_patch$"
        elif event == "SessionStart":
            group["matcher"] = "^compact$"
        return group
