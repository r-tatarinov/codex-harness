from dataclasses import dataclass
from pathlib import Path

from .checks.projects.schema import ProjectSettings

EVENTS = ("PreToolUse", "PostToolUse", "UserPromptSubmit", "Stop", "SessionStart")


@dataclass(frozen=True)
class HookStatus:
    event: str
    expected_command: str
    expected_timeout: int
    command: str | None = None
    timeout: float | None = None
    registered: bool = False
    local: bool = False
    conflicts: tuple[str, ...] = ()
    repairable: bool = False
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class InstallationOptions:
    install_deps: bool = False
    package_manager: str | None = None
    python_config: str | None = None
    disable: bool = False
    global_scope: bool = False
    language_overrides: dict[str, bool] | None = None

    def __post_init__(self) -> None:
        if self.global_scope and (self.disable or self.package_manager):
            raise ValueError(
                "Global setup cannot disable project hooks or choose a project package manager"
            )
        if self.disable and (self.install_deps or self.python_config is not None):
            raise ValueError(
                "Cannot change dependencies or global settings while disabling"
            )


@dataclass(frozen=True)
class InstallationPlan:
    settings: ProjectSettings
    options: InstallationOptions
    changes: dict[str, str]
    previous: dict[str, str | None]
    diffs: dict[str, str]
    digest: str | None
    packages: tuple[str, ...]
    package_manager: str | None
    shared_tools: dict[str, object] | None = None

    @property
    def installs_packages(self) -> bool:
        return self.options.install_deps and bool(self.packages)

    @property
    def summary(self) -> dict[str, object]:
        if self.options.global_scope:
            return {
                "scope": "global",
                "execution": "Run selected local tools in trusted Codex projects. Review /hooks after installation.",
                "changes": self.diffs,
                "digest": self.digest,
                "packages": self.packages,
                "install_shared_tools": self.installs_packages,
                "shared_tools": self.shared_tools,
            }
        files = {
            name: text
            for name, text in (self.previous | self.changes).items()
            if text is not None and Path(name).parent == self.settings.path / ".codex"
        }
        return {
            "changes": files,
            "install_dependencies": self.options.install_deps,
            "packages": self.packages,
            "package_manager": self.package_manager,
            "digest": self.digest,
        }
