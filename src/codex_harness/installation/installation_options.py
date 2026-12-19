from dataclasses import dataclass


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
