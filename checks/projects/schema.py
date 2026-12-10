from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ProjectSettings:
    root: str
    profile: str = "strict"
    languages: tuple[str, ...] = ("python",)
    analyzers: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    policy_files: tuple[str, ...] = ()
    prepare_nuxt: bool = False
    file_timeout: int = 30
    project_timeout: int = 120
    stop_attempts: int = 3
    rules: dict = field(default_factory=dict)
    limits: dict[str, int] = field(default_factory=dict)

    @property
    def path(self) -> Path:
        return Path(self.root)
