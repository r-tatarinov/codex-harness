from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.projects.project_files import ProjectFiles
from codex_harness.checks.projects.project_results import ProjectResults
from codex_harness.checks.projects.project_settings import ProjectSettings
from codex_harness.checks.regression_policy import RegressionPolicy
from codex_harness.hooks.retries.retry_scope import RetryScope
from codex_harness.hooks.retries.retry_store import RetryStore

from .hook_input import HookInput
from .hook_result import HookResult
from .hook_status import HookStatus
from .regression_report import RegressionReport
from .request_baseline import RequestBaseline


class RequestGate:
    REGRESSION_REPORT = RegressionReport
    REQUEST_BASELINE = RequestBaseline
    INPUT = HookInput
    FILES = ProjectFiles
    RESULTS = ProjectResults
    CHANGED_INPUTS = (
        "Verification inputs changed during this request. "
        "Results cannot be compared with the original baseline."
    )

    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        orchestrator: AnalyzerOrchestrator,
        policy: RegressionPolicy,
    ) -> None:
        self._settings = settings
        self._baseline = self.REQUEST_BASELINE(settings.policy_identity)
        self._report = self.REGRESSION_REPORT()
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
            file = scope.request
            enabled = self._settings.enabled_tools
            if not file.path.exists():
                if not enabled:
                    return HookResult(
                        HookStatus.NOT_APPLICABLE, "No enabled project check applies"
                    )
                if event_name == "UserPromptSubmit":
                    return self._prepare(project, file)
                raise ValueError("Missing request baseline")
            state = file.read_json()
            matches = self._baseline.matches_policy(state)
            if state["status"] != "prepared":
                return self._incomplete(file, state)
            before = self._baseline.request_findings(state, project.stop_attempts)
            if not matches and (
                state.get("last_failed_input") or state["continuations"]
            ):
                return HookResult(
                    HookStatus.CHECK_FAILED,
                    f"{self.CHANGED_INPUTS} Previous regressions remain unverified. Restore the original settings and retry.",
                )
            if not matches:
                return HookResult(HookStatus.CHECK_UNAVAILABLE, self.CHANGED_INPUTS)
            if event_name == "Stop" and enabled:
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
        if state["status"] == "unavailable":
            return self._baseline.unavailable_result(state)
        self._baseline.validate_capture(state)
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
