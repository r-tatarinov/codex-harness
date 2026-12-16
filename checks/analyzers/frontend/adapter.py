import json
from functools import partial
from pathlib import Path
from typing import cast

from ...config.schema import ToolConfig
from ...projects.schema import FRONTEND_INPUT_SUFFIXES, SCRIPT_SUFFIXES
from ..cache import FormattingCache
from ..deadline import AnalyzerDeadline
from ..schema import SourceDocument, ToolFinding
from .environment import FrontendEnvironment
from .normalization import FrontendParser
from .process import NodeProcess


class EslintAdapter:
    name = "eslint"
    ENVIRONMENT = FrontendEnvironment
    suffixes = frozenset[str]().union(*SCRIPT_SUFFIXES.values())
    project_suffixes = FRONTEND_INPUT_SUFFIXES
    project_only = False
    project_priority = 20

    def __init__(self, process: NodeProcess | None = None) -> None:
        self._process = process or NodeProcess()
        self.parser = FrontendParser()

    def available(self, root: Path) -> bool:
        package = {"tsc": "typescript"}.get(self.name, self.name)
        environment = self.ENVIRONMENT(root)
        directory = environment.resolve({package})
        return (
            environment.executable("node") is not None
            and (directory / "node_modules" / package / "package.json").is_file()
        )

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if not documents and not self.project_only:
            return []
        return self.parser.findings(self._process.execute(self.name, documents, config))


class PrettierAdapter(EslintAdapter):
    CACHE = FormattingCache
    name = "prettier"
    suffixes = EslintAdapter.project_suffixes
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
            return super().analyze(
                documents, config, baseline=baseline, project=project
            )
        deadline = AnalyzerDeadline(config)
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


class TypeScriptAdapter(EslintAdapter):
    name = "tsc"
    suffixes = SCRIPT_SUFFIXES["typescript"]
    project_only = True
    project_priority = 0


class VueTypeScriptAdapter(TypeScriptAdapter):
    name = "vue-tsc"
    suffixes = TypeScriptAdapter.suffixes | SCRIPT_SUFFIXES["vue"]
