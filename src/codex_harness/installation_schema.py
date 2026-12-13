from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .checks.projects.schema import ProjectSettings

EVENTS = ("PreToolUse", "PostToolUse", "UserPromptSubmit", "Stop")
InstructionAction = Literal["keep", "install", "remove"]
INSTRUCTION_WARNINGS = {
    "instructions_override": "AGENTS.override.md takes priority. Project instructions were left unchanged.",
    "instructions_fallback": "Creating AGENTS.md would hide a configured fallback. Project instructions were left unchanged.",
    "instructions_limit": "The proposed AGENTS.md exceeds the Codex instruction limit. Project instructions were left unchanged.",
}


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
    instructions: InstructionAction = "keep"
    python_config: str | None = None
    repair: bool = True
    disable: bool = False
    global_scope: bool = False

    def __post_init__(self) -> None:
        if self.global_scope and (
            self.disable
            or self.instructions != "keep"
            or self.install_deps
            or self.package_manager
        ):
            raise ValueError(
                "Global setup cannot change project files or install dependencies"
            )
        if self.disable and (
            self.install_deps
            or self.python_config is not None
            or self.instructions != "keep"
        ):
            raise ValueError(
                "Cannot change dependencies, instructions or global settings while disabling"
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
    instruction_warning: str | None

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
            }
        files = {
            name: text
            for name, text in (self.previous | self.changes).items()
            if text is not None and Path(name).parent == self.settings.path / ".codex"
        }
        result: dict[str, object] = {
            "changes": files,
            "install_dependencies": self.options.install_deps,
        }
        if self.options.instructions != "keep":
            path = str(self.settings.path / "AGENTS.md")
            result["instructions"] = {
                "action": self.options.instructions,
                "path": path,
                "diff": self.diffs.get(path, ""),
            }
        if self.instruction_warning:
            result["warning"] = INSTRUCTION_WARNINGS[self.instruction_warning]
        return result
