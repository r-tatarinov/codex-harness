import json
from functools import partial
from pathlib import Path
from typing import cast

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.formatting_cache import FormattingCache
from codex_harness.checks.analyzers.frontend.frontend_analyzer import FrontendAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.projects.project_settings import (
    FRONTEND_INPUT_SUFFIXES,
)

from .node_process import NodeProcess


class PrettierAdapter(FrontendAnalyzer):
    ANALYZER_DEADLINE = AnalyzerDeadline
    CACHE = FormattingCache
    name = "prettier"
    suffixes = FRONTEND_INPUT_SUFFIXES
    project_batch_size = 128

    def __init__(self, process: NodeProcess | None = None) -> None:
        super().__init__(process)
        self.cache = self.CACHE()

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if not documents:
            return []
        deadline = self.ANALYZER_DEADLINE(config)
        return self.cache.analyze(
            documents,
            config,
            partial(self._runtime, documents[0], config, deadline),
            partial(self._check, deadline),
        )

    def format_documents(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> dict[str, str]:
        rows = self._process.execute(self.name, documents, config, action="format")
        paths = {str(document.path) for document in documents}
        formatted: dict[str, str] = {}
        for row in rows:
            path = row.get("path")
            source = row.get("source")
            if not isinstance(path, str) or path not in paths:
                raise RuntimeError("Prettier returned an unrequested formatted file")
            if path in formatted or not isinstance(source, str):
                raise RuntimeError("Prettier returned malformed formatted sources")
            formatted[path] = source
        return formatted

    def _runtime(
        self, document: SourceDocument, config: ToolConfig, deadline: AnalyzerDeadline
    ) -> str:
        environment = self.ENVIRONMENT(document.working_directory)
        root = Path(cast(str, config.options["tool_root"]))
        manifest = root / "node_modules/prettier/package.json"
        node = environment.executable("node")
        if node is None:
            raise RuntimeError("Prettier needs Node.js")
        return json.dumps(
            [
                str(root),
                manifest.read_text(encoding="utf-8"),
                node,
                self._process.version(
                    node,
                    document.working_directory,
                    deadline.configuration().timeout_seconds,
                ),
            ]
        )

    def _check(
        self, deadline: AnalyzerDeadline, documents: tuple[SourceDocument, ...]
    ) -> list[ToolFinding]:
        return self.parser.findings(
            self._process.execute(self.name, documents, deadline.configuration())
        )
