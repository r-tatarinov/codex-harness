import hashlib
import json
from dataclasses import asdict
from functools import cached_property
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.defaults import DEFAULTS
from codex_harness.checks.file_lock import FileLock

from .model_choice import ModelChoice
from .model_router import ModelRouter
from .orchestration_profile import OrchestrationProfile
from .profile_selection import ProfileSelection


class ProfileStore:
    FILE = AtomicFile
    ROUTER = ModelRouter

    def __init__(self, root: Path) -> None:
        self.directory = root / "config"

    def load(self, workspace: str, thread: str | None = None) -> ProfileSelection:
        try:
            return self._read(workspace, thread)
        except (ValueError, TypeError, OSError, RuntimeError):
            return ProfileSelection({}, (), warning="invalidOrchestration")

    def save(
        self,
        workspace: str,
        thread: str | None,
        revision: str,
        choice: str,
        profiles: dict | None = None,
        models: dict[str, dict] | None = None,
    ) -> ProfileSelection:
        file = self._files(workspace, thread)[-1]
        with self._lock(file).held():
            current = self._read(workspace, thread, revision)
            if profiles is not None:
                if thread:
                    raise ValueError("Edit profiles in settings")
                current.replace_profiles(
                    profiles, self.ROUTER(models or {}, current.models)
                )
            if choice == "inherit" and not thread and workspace == "global":
                raise ValueError("Global settings have no parent")
            if choice not in {"inherit", "codex"} and choice not in current.profiles:
                raise ValueError("Unknown orchestration profile")
            data = self._settings(choice, current)
            if choice == "codex" and current.preferred in current.profiles:
                data["profile"] = current.preferred
            if current.local:
                data["profiles"] = {
                    key: asdict(current.profiles[key]) for key in current.local
                }
            self._write(file, data)
            return self._read(workspace, thread)

    def save_initial(
        self, workspace: str, thread: str, selection: ProfileSelection
    ) -> None:
        data = self._settings(selection.choice, selection)
        if selection.manual:
            data["manual"] = asdict(selection.manual)
        if not data:
            return
        file = self._files(workspace, thread)[-1]
        with self._lock(file).held():
            if file.path.exists():
                raise ValueError("This chat already has orchestration settings")
            self._write(file, data)

    def remember(
        self,
        workspace: str,
        thread: str,
        current: ProfileSelection,
        native: ModelChoice,
        applied: ModelChoice,
        manual: bool,
    ) -> None:
        file = self._files(workspace, thread)[-1]
        with self._lock(file).held():
            self._read(workspace, thread, current.revision)
            data = self._settings(current.choice)
            if current.active:
                original = current.original if current.last == native else native
                data.update(original=asdict(original or native), last=asdict(applied))
                if manual or current.manual:
                    data["manual"] = asdict(applied)
            self._write(file, data)

    def forget(self, workspace: str, thread: str) -> None:
        file = self._files(workspace, thread)[-1]
        if file.path.is_file():
            with self._lock(file).held():
                file.path.unlink(missing_ok=True)

    def _read(
        self, workspace: str, thread: str | None, revision: str | None = None
    ) -> ProfileSelection:
        defaults = self._defaults
        result = ProfileSelection(defaults.profiles.copy(), defaults.models)
        digest = hashlib.sha256()
        files = self._files(workspace, thread)
        for index, file in enumerate(files):
            if file.path.resolve() != file.path:
                raise ValueError("Invalid orchestration storage")
            raw = self._content(file.path)
            digest.update(raw.encode() + b"\x00")
            data = json.loads(raw) if raw else {}
            chat = bool(thread and file is files[-1])
            if not isinstance(data, dict):
                raise TypeError("Expected orchestration settings")
            allowed = {"manual", "original", "last"} if chat else {"profiles"}
            if data.keys() - {"enabled", "profile", "schema_version"} - allowed:
                raise ValueError("Unknown orchestration setting")
            result.layer(data, global_scope=index == 0, chat=chat)
        result.revision = digest.hexdigest()
        if revision is not None and revision != result.revision:
            raise ValueError("Orchestration changed. Reload the settings.")
        return result

    @cached_property
    def _defaults(self) -> ProfileSelection:
        builtins = json.loads(
            DEFAULTS.joinpath("orchestration.json").read_text(encoding="utf-8")
        )
        profiles = {
            key: OrchestrationProfile.parse(data)
            for key, data in builtins["profiles"].items()
        }
        return ProfileSelection(profiles, tuple(builtins["models"]))

    def _files(self, workspace: str, thread: str | None) -> list[AtomicFile]:
        files = [self.FILE(self.directory / "orchestration.json")]
        overrides = self.directory / "orchestration"
        if workspace != "global":
            if not workspace.isalnum():
                raise ValueError("Invalid workspace")
            files.append(self.FILE(overrides / f"{workspace}.json"))
        if thread:
            key = hashlib.sha256(f"{workspace}/{thread}".encode()).hexdigest()
            files.append(self.FILE(overrides / "chats" / f"{key}.json"))
        return files

    def _lock(self, file: AtomicFile) -> FileLock:
        lock = self.directory / "orchestration.lock"
        if lock.resolve() != lock or file.path.resolve() != file.path:
            raise ValueError("Invalid orchestration storage")
        file.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        return FileLock(lock)

    @staticmethod
    def _content(path: Path) -> str:
        try:
            if not path.is_file():
                return ""
            if path.stat().st_size > 512 * 1024:
                raise ValueError("Orchestration settings too large")
            return path.read_text("utf-8")
        except FileNotFoundError:
            return ""

    @staticmethod
    def _settings(choice: str, history: ProfileSelection | None = None) -> dict:
        data: dict = {}
        if choice == "codex":
            data["enabled"] = False
        elif choice != "inherit":
            data.update(enabled=True, profile=choice)
        if history and history.original and history.last:
            data.update(original=asdict(history.original), last=asdict(history.last))
        return data

    @staticmethod
    def _write(file: AtomicFile, data: dict) -> None:
        if not data:
            file.path.unlink(missing_ok=True)
            return
        content = (
            json.dumps({"schema_version": 1, **data}, indent=2, ensure_ascii=False)
            + "\n"
        )
        if file.path.exists() and file.read_text() == content:
            return
        file.write_text(content)
