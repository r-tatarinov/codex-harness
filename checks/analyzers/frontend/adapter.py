from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..schema import SourceDocument, ToolFinding
from .environment import FrontendEnvironment
from .normalization import findings
from .process import NodeProcess


class EslintAdapter:
    name = "eslint"
    suffixes = frozenset(
        {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue"}
    )
    project_suffixes = suffixes | frozenset(
        {".json", ".jsonc", ".css", ".scss", ".less", ".html", ".md", ".yaml", ".yml"}
    )
    project_only = False
    project_priority = 20

    def __init__(self, process: NodeProcess | None = None) -> None:
        self._process = process or NodeProcess()

    def available(self, root: Path) -> bool:
        package = {"tsc": "typescript"}.get(self.name, self.name)
        directory = FrontendEnvironment(root).resolve({package})
        return (
            FrontendEnvironment(root).executable("node") is not None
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
        return findings(self._process.execute(self.name, documents, config))


class PrettierAdapter(EslintAdapter):
    name = "prettier"
    suffixes = EslintAdapter.project_suffixes

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if not project or len(documents) < 2:
            return super().analyze(
                documents, config, baseline=baseline, project=project
            )
        deadline = AnalyzerDeadline(config)
        result: list[ToolFinding] = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [
                pool.submit(
                    self._process.execute,
                    self.name,
                    documents[offset::2],
                    deadline.configuration(),
                )
                for offset in range(2)
            ]
            for operation in pending:
                result.extend(findings(operation.result()))
        order = {str(document.path): index for index, document in enumerate(documents)}
        result.sort(key=lambda finding: order[finding.path])
        return result


class TypeScriptAdapter(EslintAdapter):
    name = "tsc"
    suffixes = frozenset({".ts", ".tsx", ".mts", ".cts"})
    project_only = True
    project_priority = 0


class VueTypeScriptAdapter(TypeScriptAdapter):
    name = "vue-tsc"
    suffixes = TypeScriptAdapter.suffixes | frozenset({".vue"})
