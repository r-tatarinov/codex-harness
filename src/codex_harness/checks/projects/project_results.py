from pathlib import Path

from codex_harness.checks.analyzers.finding_cache import FindingCache
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.paths import HARNESS_ROOT
from codex_harness.checks.config.quality_config import QualityConfig

from .analysis_context import AnalysisContext


class ProjectResults(FindingCache):
    CONTEXT = AnalysisContext
    RECORD_LIMIT = 32 * 1024 * 1024

    def __init__(self, settings: QualityConfig) -> None:
        super().__init__(HARNESS_ROOT.resolve() / "cache" / "project")
        self.context = self.CONTEXT(settings)
        self.tools = {tool.name for tool in settings.enabled_tools}

    def lookup(self, key: str, paths: tuple[Path, ...]) -> list[ToolFinding] | None:
        findings = self.read(key)
        allowed = {str(path) for path in paths}
        if findings is not None and all(
            item.tool in self.tools and item.path in allowed for item in findings
        ):
            return findings
        return None

    def retain(self, key: str, findings: list[ToolFinding]) -> None:
        self.write(key, findings)
        self.trim()
