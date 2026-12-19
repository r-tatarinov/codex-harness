from pydantic import BaseModel


class Analyzer(BaseModel):
    id: str
    name: str
    languages: tuple[str, ...]
    version: str | None
    available: bool
    has_rules: bool
    applicable: bool
    recommended: bool
    dependencies: dict[str, str | None]
    missing: list[str]
    conflicts: tuple[str, ...]
