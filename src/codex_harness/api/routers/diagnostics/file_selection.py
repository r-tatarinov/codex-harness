from pydantic import Field

from codex_harness.api.routers.diagnostics.consent import Consent


class FileSelection(Consent):
    files: list[str] = Field(min_length=1, max_length=50)
