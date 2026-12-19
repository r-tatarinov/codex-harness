from pydantic import BaseModel

from codex_harness.api.routers.analyzers.analyzer import Analyzer


class Catalog(BaseModel):
    languages: tuple[str, ...]
    analyzers: list[Analyzer]
    packages: tuple[str, ...]
    manager: str | None
    shared_root: str | None
    conflict: bool
