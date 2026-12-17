from difflib import unified_diff
from pathlib import Path

import tomlkit

from ...checks.storage import AtomicFile
from .permission_schema import BUILTIN_SANDBOXES, PermissionValues


class PermissionDocument:
    FILE = AtomicFile

    def __init__(self, path: Path, *, chat: bool = False) -> None:
        self.path = path
        self.chat = chat

    def read(self) -> str:
        if self.path.resolve() != self.path:
            raise ValueError("Symlinked permission configuration is unsupported")
        if not self.path.exists():
            return ""
        return self.path.read_text(encoding="utf-8")

    def values(self, text: str) -> dict:
        if self.chat:
            return PermissionValues.model_validate_json(text or "{}").model_dump(
                exclude_none=True
            )
        raw = tomlkit.parse(text).unwrap()
        return PermissionValues.from_config(raw).model_dump(exclude_none=True)

    def render(self, previous: str, values: PermissionValues) -> str:
        if self.chat:
            return values.model_dump_json(exclude_none=True) + "\n"
        document = tomlkit.parse(previous)
        original = self.values(previous)
        for key, value in values.model_dump().items():
            if original.get(key) == value:
                continue
            if key == "default_permissions":
                self._access(document, value)
            elif value is None:
                document.pop(key, None)
            else:
                document[key] = value
        return tomlkit.dumps(document)

    def _access(self, document: tomlkit.TOMLDocument, value: str | None) -> None:
        if "sandbox_mode" in document and value in BUILTIN_SANDBOXES:
            document["sandbox_mode"] = BUILTIN_SANDBOXES[value]
            return
        document.pop("sandbox_mode", None)
        if value is None:
            document.pop("default_permissions", None)
            return
        document.pop("sandbox_workspace_write", None)
        document["default_permissions"] = value

    def edits(self, previous: str, proposed: str) -> list[dict]:
        old, new = (tomlkit.parse(text).unwrap() for text in (previous, proposed))
        keys = (
            *PermissionValues.model_fields,
            "sandbox_mode",
            "sandbox_workspace_write",
        )
        return [
            {"keyPath": key, "value": new.get(key), "mergeStrategy": "replace"}
            for key in keys
            if old.get(key) != new.get(key)
        ]

    def diff(self, previous: str, proposed: str) -> str:
        old, new = (self.values(text) for text in (previous, proposed))
        before, after = (
            [f"{key} = {value!r}\n" for key, value in sorted(values.items())]
            for values in (old, new)
        )
        return "".join(
            unified_diff(
                before,
                after,
                fromfile="Current permissions",
                tofile="Selected permissions",
            )
        )

    def write(self, text: str, expected: str) -> None:
        if self.read() != expected:
            raise ValueError("Permission configuration changed. Refresh the preview.")
        self.path.parent.mkdir(exist_ok=True)
        if self.path.parent.resolve() != self.path.parent:
            raise ValueError("Symlinked permission configuration is unsupported")
        file = self.FILE(self.path)
        if expected:
            file.backup_to(self.path.with_suffix(self.path.suffix + ".bak"))
        mode = self.path.stat().st_mode & 0o777 if self.path.is_file() else 0o600
        file.write_bytes(file.encoded(text), mode=mode)
