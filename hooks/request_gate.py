from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from pathlib import Path

from codex_harness.hooks.parsing import RequestBaseline
from codex_harness.hooks.presentation import RegressionReport
from codex_harness.hooks.validation import HookInput

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.analyzers.schema import ToolFinding
from ..checks.config.schema import QualityConfig
from ..checks.contracts import RegressionPolicy
from ..checks.projects.files import ProjectFiles
from ..checks.projects.results import ProjectResults
from ..checks.projects.schema import ProjectSettings
from ..checks.storage import AtomicFile
from .retry_state import RetryScope, RetryStore
from .schema import HookResult, HookStatus


class RequestGate:
    INPUT = HookInput
    FILES = ProjectFiles
    RESULTS = ProjectResults

    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        orchestrator: AnalyzerOrchestrator,
        policy: RegressionPolicy,
    ) -> None:
        self._settings = settings
        self._baseline = RequestBaseline(settings.policy_identity)
        self._report = RegressionReport()
        self._retries = retries
        self._orchestrator = orchestrator
        self._policy = policy
        self._results = self.RESULTS(settings)

    def execute(self, event: dict, event_name: str) -> HookResult:
        project = self._settings.project
        if project is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE, "No project request gate configured"
            )
        scope = self._retries.scope(event)
        with scope.locked():
            file = AtomicFile(scope.path / "request.json")
            if not self._settings.enabled_tools:
                if file.path.exists():
                    self._baseline.validate_request_policy(file.read_json())
                return HookResult(
                    HookStatus.NOT_APPLICABLE, "No enabled project check applies"
                )
            if event_name == "UserPromptSubmit" and (not file.path.exists()):
                return self._prepare(project, file)
            state = file.read_json()
            if state["status"] != "prepared":
                return self._incomplete(file, state)
            before = self._baseline.request_findings(state, project.stop_attempts)
            if event_name == "Stop":
                return self._verify(project, file, scope, state, before)
            return HookResult(HookStatus.PREPARED, "Existing request baseline retained")

    def _prepare(self, project: ProjectSettings, file: AtomicFile) -> HookResult:
        state = {
            "schema_version": 1,
            "policy": self._settings.policy_identity,
            "status": "processing",
            "continuations": 0,
        }
        file.write_json(state)
        files = self.FILES(project, self._orchestrator.input_suffixes)
        paths, fingerprint = files.snapshot()
        state["input"] = fingerprint
        file.write_json(state)
        findings, warnings = self._analyze(
            project,
            files,
            paths,
            fingerprint,
            progress=partial(self._record_analyzer, file, state),
        )
        if warnings:
            return self._unavailable(file, state, "\n".join(warnings))
        file.write_json(
            {
                **state,
                "status": "prepared",
                "findings": [asdict(item) for item in findings],
            }
        )
        return HookResult(HookStatus.PREPARED, "Immutable request baseline captured")

    def _verify(
        self,
        project: ProjectSettings,
        file: AtomicFile,
        scope: RetryScope,
        state: dict,
        before: list[ToolFinding],
    ) -> HookResult:
        files = self.FILES(project, self._orchestrator.input_suffixes)
        paths, fingerprint = files.snapshot()
        if state.get("last_failed_input") == fingerprint:
            return HookResult(
                HookStatus.CHECK_FAILED,
                "Project is unchanged since the last failed Stop; automatic correction stopped",
            )
        after, warnings = self._analyze(project, files, paths, fingerprint)
        regressions = self._policy.compare(before, after)
        scope.report(after, regressions, project=True, incomplete=bool(warnings))
        if warnings and (not regressions):
            return HookResult(HookStatus.CHECK_UNAVAILABLE, "\n".join(warnings))
        if not regressions:
            return HookResult(
                HookStatus.PASS,
                "Project has no regressions against the request baseline",
            )
        reason = self._report.render(regressions, warnings)
        if state["continuations"] >= project.stop_attempts:
            return HookResult(
                HookStatus.CHECK_FAILED, "Stop correction limit reached\n" + reason
            )
        retry = self._record_failure(scope, file, state, fingerprint)
        return HookResult(HookStatus.CHECK_FAILED, reason, continue_agent=retry)

    def _analyze(
        self,
        project: ProjectSettings,
        files: ProjectFiles,
        paths: tuple[Path, ...],
        fingerprint: str,
        *,
        progress: Callable[[str], None] | None = None,
    ) -> tuple[list[ToolFinding], list[str]]:
        self._orchestrator.verify()
        key = self._results.context.identity(project, fingerprint)
        cached = self._results.lookup(key, paths) if key else None
        warnings: list[str] = []
        findings = cached
        if findings is None:
            findings = self._orchestrator.analyze_files(
                paths,
                cwd=project.path,
                progress=progress,
                on_unavailable=warnings.append,
            )
        else:
            self._orchestrator.verify()
        files.verify_unchanged(fingerprint, "project verification")
        if key and self._results.context.identity(project, fingerprint) != key:
            raise ValueError("Analysis context changed during project verification")
        if key and cached is None and not warnings:
            self._results.retain(key, findings)
        return findings, warnings

    def _incomplete(self, file: AtomicFile, state: dict) -> HookResult:
        self._baseline.capture_input(state)
        if state["status"] == "unavailable":
            return HookResult(
                HookStatus.CHECK_UNAVAILABLE,
                self.INPUT.identifier(state.get("reason"), "analyzer failure"),
            )
        analyzer = self.INPUT.identifier(state.get("analyzer", "startup"), "analyzer")
        return self._unavailable(
            file, state, f"Request baseline capture was interrupted during {analyzer}."
        )

    def _unavailable(self, file: AtomicFile, state: dict, detail: str) -> HookResult:
        reason = f"{detail}\nNo request baseline. Start a new request to retry."
        file.write_json({**state, "status": "unavailable", "reason": reason})
        return HookResult(HookStatus.CHECK_UNAVAILABLE, reason)

    def _record_analyzer(self, file: AtomicFile, state: dict, name: str) -> None:
        state["analyzer"] = name
        file.write_json(state)

    def _record_failure(
        self, scope: RetryScope, file: AtomicFile, state: dict, fingerprint: str
    ) -> bool:
        retry = scope.load().consecutive_failed_attempts < self._settings.max_attempts
        if retry:
            state["continuations"] += 1
        state["last_failed_input"] = fingerprint
        file.write_json(state)
        return retry
