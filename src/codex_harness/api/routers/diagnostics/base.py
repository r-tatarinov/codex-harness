from dataclasses import replace
from pathlib import Path

from litestar import Controller

from ....checks.analyzers.orchestrator import AnalyzerOrchestrator
from ....checks.analyzers.registry import BUILTIN_ANALYZERS
from ....checks.analyzers.schema import SourceDocument, ToolFinding
from ....checks.config import HARNESS_ROOT
from ...context import ProjectContext


class DiagnosticsBaseRouter(Controller):
    def check_files(
        self, project: ProjectContext, files: list[str]
    ) -> list[ToolFinding]:
        root = project.project_root()
        selected = [self._resolve(root, name) for name in dict.fromkeys(files)]
        settings = project.loader.load_for(root, HARNESS_ROOT, read_only=True)
        orchestrator = AnalyzerOrchestrator(
            settings, (adapter() for adapter in BUILTIN_ANALYZERS)
        )
        documents = tuple(self._document(root, path, orchestrator) for path in selected)
        findings = orchestrator.analyze_documents(documents)
        return [
            replace(finding, path=str(Path(finding.path).relative_to(root)))
            for finding in findings
        ]

    def _resolve(self, root: Path, name: str) -> Path:
        relative = Path(name)
        candidate = root / relative
        resolved = candidate.resolve()
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not resolved.is_relative_to(root)
            or resolved != candidate
            or not resolved.is_file()
            or resolved.stat().st_size > 4_194_304
        ):
            raise ValueError("Select regular project files up to 4 MiB each")
        return resolved

    def _document(
        self, root: Path, path: Path, orchestrator: AnalyzerOrchestrator
    ) -> SourceDocument:
        if not orchestrator.applicable(path):
            raise ValueError(f"No enabled file check applies to {path.name}")
        return SourceDocument(path, path.read_text(encoding="utf-8"), root)
