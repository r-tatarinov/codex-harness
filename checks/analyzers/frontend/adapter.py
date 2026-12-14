from pathlib import Path

from ...config.schema import ToolConfig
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


class TypeScriptAdapter(EslintAdapter):
    name = "tsc"
    suffixes = frozenset({".ts", ".tsx", ".mts", ".cts"})
    project_only = True
    project_priority = 0


class VueTypeScriptAdapter(TypeScriptAdapter):
    name = "vue-tsc"
    suffixes = TypeScriptAdapter.suffixes | frozenset({".vue"})
