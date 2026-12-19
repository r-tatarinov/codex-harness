from difflib import unified_diff
from pathlib import Path

import tomlkit

from codex_harness.agent.configuration.codex_document import CodexDocument

from .permission_values import BUILTIN_SANDBOXES, PermissionValues


class PermissionDocument(CodexDocument):
    def __init__(self, path: Path, *, chat: bool = False) -> None:
        super().__init__(path)
        self.chat = chat

    def render(
        self, previous: str, values: PermissionValues, *, preset: bool = False
    ) -> str:
        if self.chat:
            return values.model_dump_json(exclude_none=True) + "\n"
        document = tomlkit.parse(previous)
        original = self.values(previous)
        for key, value in values.model_dump().items():
            if preset and key == "default_permissions":
                document.pop("sandbox_mode", None)
                self._access(document, value)
                continue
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

    def diff(self, previous: str, proposed: str) -> str:
        old, new = (self.values(text) for text in (previous, proposed))
        if not self.chat:
            for text, values in ((previous, old), (proposed, new)):
                legacy = tomlkit.parse(text).unwrap().get("sandbox_workspace_write")
                if legacy is not None:
                    values["sandbox_workspace_write"] = legacy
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

    def values(self, text: str) -> dict:
        if self.chat:
            return PermissionValues.model_validate_json(text or "{}").model_dump(
                exclude_none=True
            )
        raw = tomlkit.parse(text).unwrap()
        return PermissionValues.from_config(raw).model_dump(exclude_none=True)
