from pydantic import BaseModel


class Preview(BaseModel):
    id: str
    diffs: dict[str, str]
    digest: str | None
    packages: tuple[str, ...]
    package_manager: str | None
    warnings: list[str]
    blockers: list[str]
    package_files: list[str]
    required_actions: list[str]
    requires_execution: bool
    changes_python: bool
