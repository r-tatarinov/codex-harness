from pydantic import BaseModel

from ...project_schema import Draft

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
SCRIPT_LANGUAGES = ("javascript", "typescript", "vue", "nuxt")
LANGUAGES = {
    "eslint": SCRIPT_LANGUAGES,
    "prettier": SCRIPT_LANGUAGES,
    "tsc": ("typescript",),
    "vue-tsc": ("vue", "nuxt"),
}
CONFLICTS = {"tsc": ("vue-tsc",), "vue-tsc": ("tsc",)}


class CatalogRequest(Draft):
    use_recommended: bool = False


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
    analyzers: list[Analyzer]
    packages: tuple[str, ...]
    manager: str | None
    shared_root: str | None
    conflict: bool
