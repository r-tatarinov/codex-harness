import json
import os
import shlex
import subprocess
import tomllib
from pathlib import Path

from .checks.projects.schema import ProjectSettings
from .doctor.parsing import (
    command_tokens,
    effective_command,
    existing_handlers,
    source_paths,
)


class HookRegistration:
    def __init__(self, root: Path, scripts: Path) -> None:
        self.root = root
        self.scripts = scripts

    def changes(self, settings: ProjectSettings) -> dict[str, str]:
        home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
        sources = {}
        for path in source_paths(self.root, home):
            if path.exists():
                text = path.read_text()
                sources[path] = (
                    json.loads(text) if path.suffix == ".json" else tomllib.loads(text)
                )
        target = self.root / ".codex/hooks.json"
        raw = sources.get(target, {})
        hooks = raw.setdefault("hooks", {})
        for event in ("PreToolUse", "PostToolUse", "UserPromptSubmit", "Stop"):
            found = existing_handlers(sources, event)
            if len(found) > 1:
                raise ValueError(
                    f"Duplicate {event} Harness hooks; resolve them before init"
                )
            pre = event in {"PreToolUse", "UserPromptSubmit"}
            command = (
                self.scripts
                / f"codex-harness-{'pre' if pre else 'post'}-tool{'.exe' if os.name == 'nt' else ''}"
            )
            timeout = (
                (settings.file_timeout * len(settings.analyzers) + 30)
                if "ToolUse" in event
                else settings.project_timeout * len(settings.analyzers) + 30
            )
            if found:
                if command_tokens(effective_command(found[0])) != [str(command)]:
                    raise ValueError(
                        f"Existing {event} uses another Harness installation; update it explicitly"
                    )
                if found[0].get("async", False):
                    raise ValueError(
                        f"Existing {event} is asynchronous; use a synchronous hook"
                    )
                if found[0].get("timeout", 600) < timeout:
                    raise ValueError(
                        f"Existing {event} timeout must be at least {timeout} seconds; update it before init"
                    )
                continue
            group: dict = {
                "hooks": [
                    {
                        "type": "command",
                        "command": (
                            subprocess.list2cmdline([str(command)])
                            if os.name == "nt"
                            else shlex.quote(str(command))
                        ),
                        "timeout": timeout,
                    }
                ]
            }
            if "ToolUse" in event:
                group["matcher"] = "^apply_patch$"
            hooks.setdefault(event, []).append(group)
        return {str(target): json.dumps(raw, indent=2) + "\n"}
