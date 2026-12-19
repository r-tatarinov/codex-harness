from dataclasses import dataclass
from pathlib import Path

from codex_harness.checks.projects.project_settings import ProjectSettings
from codex_harness.installation.installation_options import InstallationOptions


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

    @property
    def installs_packages(self) -> bool:
        return self.options.install_deps and bool(self.packages)
