from pydantic import BaseModel

from ...project_schema import Draft, Language

TOOL_NAMES = {
    "ruff": "Ruff",
    "flake8": "Flake8",
    "black": "Black",
    "mypy": "MyPy",
    "pylint": "Pylint",
    "eslint": "ESLint",
    "prettier": "Prettier",
    "tsc": "TypeScript Compiler",
    "vue-tsc": "Vue TypeScript Compiler",
}
CONFLICTS = {"tsc": ("vue-tsc",), "vue-tsc": ("tsc",)}


class CatalogRequest(Draft):
    use_recommended: bool = False
    detected: list[Language] | None = None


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


class Catalog(BaseModel):
    languages: tuple[str, ...]
    analyzers: list[Analyzer]
    packages: tuple[str, ...]
    manager: str | None
    shared_root: str | None
    conflict: bool
