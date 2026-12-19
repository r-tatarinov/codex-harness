import json
from functools import partial
from importlib.metadata import PackageNotFoundError, requires, version

from packaging.requirements import InvalidRequirement, Requirement

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.formatting_cache import FormattingCache
from codex_harness.checks.analyzers.python_analyzer import PythonAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig

from .black_process import BlackProcess


class BlackAdapter(PythonAnalyzer):
    ANALYZER_DEADLINE = AnalyzerDeadline
    CACHE = FormattingCache
    name = "black"
    PROCESS = BlackProcess
    project_batch_size = 1024

    def __init__(self) -> None:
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
        check = self._check if project else self._check_files
        execute = partial(check, deadline=deadline)
        return self.cache.analyze(documents, config, self._runtime, execute)

    def format_documents(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> dict[str, str]:
        process = self.PROCESS(config)
        return process.format_documents(documents)

    def _runtime(self) -> str | None:
        try:
            peers = {"black": version("black")}
            for value in requires("black") or ():
                requirement = Requirement(value)
                if requirement.marker is None or requirement.marker.evaluate(
                    {"extra": ""}
                ):
                    peers[requirement.name] = version(requirement.name)
            return json.dumps(peers, sort_keys=True)
        except (PackageNotFoundError, InvalidRequirement):
            return None

    def _check_files(
        self, documents: tuple[SourceDocument, ...], deadline: AnalyzerDeadline
    ) -> list[ToolFinding]:
        result: list[ToolFinding] = []
        for document in documents:
            process = self.PROCESS(deadline.configuration())
            result.extend(
                self._finding(path, location)
                for path, location in process.run_check(document).items()
            )
        return result

    def _check(
        self, documents: tuple[SourceDocument, ...], deadline: AnalyzerDeadline
    ) -> list[ToolFinding]:
        process = self.PROCESS(deadline.configuration())
        report = process.run_project_check(documents)
        for document in documents:
            if document.path.read_bytes().decode("utf-8") != document.source:
                raise RuntimeError("Project changed during Black analysis")
        return [self._finding(path, location) for path, location in report.items()]

    def _finding(self, path: str, location: list[int] | None) -> ToolFinding:
        if location is None:
            return ToolFinding(
                "black", "BLACK_FORMAT", "File would be reformatted", path, 1
            )
        line, column = location
        return ToolFinding(
            "black", "SyntaxError", "Source syntax is invalid", path, line, column
        )
