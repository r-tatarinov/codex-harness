import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.snapshots.snapshot import Snapshot


class HookInput:
    def validate_event(self, value: object, event_name: str) -> dict | None:
        if not isinstance(value, dict):
            raise TypeError("Hook input must be a JSON object")
        if value.get("hook_event_name") != event_name:
            raise ValueError("hook_event_name does not match the entry point")
        if event_name in {"PreToolUse", "PostToolUse"}:
            if self.identifier(value.get("tool_name"), "tool_name") != "apply_patch":
                return None
            self.identifier(value.get("tool_use_id"), "tool_use_id")
            tool_input = value.get("tool_input")
            if not isinstance(tool_input, dict):
                raise TypeError("tool_input must be an object")
            self.identifier(tool_input.get("command"), "tool_input.command")
        cwd = self.identifier(value.get("cwd"), "cwd")
        return {**value, "cwd": Path(cwd).resolve()}

    @classmethod
    def session_scope(cls, event: dict, session: object) -> list[str]:
        values = [cls.identifier(session, "session_id"), str(event["cwd"])]
        if "agent_id" in event or "agent_type" in event:
            values.append(cls.identifier(event.get("agent_id"), "agent_id"))
        return values

    @classmethod
    def policy_digest(cls, settings: QualityConfig) -> str:
        return cls.digest(json.dumps(asdict(settings), sort_keys=True))

    @classmethod
    def fingerprints(cls, snapshot: Snapshot) -> dict[str, str | None]:
        result = {}
        for name, value in snapshot.files.items():
            content = value["content"]
            result[name] = cls.digest(content) if content is not None else None
        return result

    @staticmethod
    def identifier(value: object, name: str) -> str:
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError(f"Missing or invalid {name}; cannot determine retry scope")
        return value

    @staticmethod
    def digest(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    @staticmethod
    def checked_paths(
        event: dict, applicable: Callable[[Path], bool], root: Path | None = None
    ) -> list[Path]:
        command = event["tool_input"]["command"]
        lines = command.strip().splitlines()
        if lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
            raise ValueError("Cannot determine files from malformed apply_patch input")
        names = re.findall(
            "^\\*\\*\\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\\s*$",
            command,
            re.MULTILINE,
        )
        paths = dict.fromkeys((event["cwd"] / name.strip()).resolve() for name in names)
        directory = root if root is not None else event["cwd"]
        return [
            path
            for path in paths
            if path.is_relative_to(directory) and applicable(path)
        ]

    @staticmethod
    def validate_fingerprint(value: object, source: str) -> None:
        if value is None:
            return
        if (
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
        ):
            raise ValueError(f"Invalid {source} fingerprint")
