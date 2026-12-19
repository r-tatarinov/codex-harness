from typing import Protocol

from codex_harness.checks.config.tool_config import ToolConfig

from .source_document import SourceDocument


class FormatterAdapter(Protocol):
    name: str
    suffixes: frozenset[str]

    def format_documents(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> dict[str, str]: ...
