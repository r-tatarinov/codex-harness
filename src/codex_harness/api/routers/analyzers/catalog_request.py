from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_schema import Language


class CatalogRequest(Draft):
    use_recommended: bool = False
    detected: list[Language] | None = None
