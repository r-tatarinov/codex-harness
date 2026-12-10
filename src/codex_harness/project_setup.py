from pathlib import Path

from .checks.projects.detection import StackDetector
from .checks.projects.policy import ProjectPolicy
from .checks.projects.schema import ProjectSettings
from .checks.storage import AtomicFile
from .hook_registration import HookRegistration
from .setup_parsing import project_settings, project_text


class ProjectSetup:
    def __init__(
        self, policy: ProjectPolicy, hooks: HookRegistration, detector: StackDetector
    ) -> None:
        self.root = policy.root
        self._policy = policy
        self._hooks = hooks
        self._detector = detector

    def settings(self, arguments: dict) -> ProjectSettings:
        existing = (
            self._policy.load()
            if (self.root / ".codex/harness.toml").exists()
            else None
        )
        languages = () if existing is not None else self._detector.detect(self.root)
        return project_settings(self.root, arguments, existing, languages)

    def preview(self, settings: ProjectSettings) -> dict[str, str]:
        changes = {str(self.root / ".codex/harness.toml"): project_text(settings)}
        changes.update(self._hooks.changes(settings))
        return changes

    def apply(self, changes: dict[str, str]) -> None:
        for name, text in changes.items():
            file = AtomicFile(Path(name))
            file.path.parent.mkdir(parents=True, exist_ok=True)
            if file.path.exists() and file.read_text() != text:
                file.backup_to(file.path.with_suffix(file.path.suffix + ".bak"))
            file.write_text(text)
