from dataclasses import asdict
from functools import partial

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.config.schema import QualityConfig
from ..checks.contracts import RegressionPolicy
from ..checks.projects.files import ProjectFiles
from ..checks.projects.schema import ProjectSettings
from ..checks.storage import AtomicFile
from .parsing import capture_input, request_findings
from .presentation import build_reason
from .retry_state import RetryScope, RetryStore
from .schema import HookResult, HookStatus


class RequestGate:
    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        orchestrator: AnalyzerOrchestrator,
        policy: RegressionPolicy,
    ) -> None:
        self._settings = settings
        self._retries = retries
        self._orchestrator = orchestrator
        self._policy = policy

    def execute(self, event: dict, event_name: str) -> HookResult:
        project = self._settings.project
        if project is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE, "No project request gate configured"
            )
        scope = self._retries.scope(event)
        with scope.locked():
            file = AtomicFile(scope.path / "request.json")
            if event_name == "UserPromptSubmit":
                return self._prepare(project, file)
            return self._verify(project, file, scope)

    def _prepare(self, project: ProjectSettings, file: AtomicFile) -> HookResult:
        state = self._pending(project, file)
        if state is None:
            return HookResult(HookStatus.PREPARED, "Existing request baseline retained")
        files = ProjectFiles(project, self._orchestrator.input_suffixes)
        paths, fingerprint = files.snapshot()
        if (
            "input" in state
            and capture_input(state, self._settings.policy_identity) != fingerprint
        ):
            raise ValueError(
                "Project changed since interrupted capture; start a new Codex request"
            )
        state["input"] = fingerprint
        file.write_json(state)
        findings = self._orchestrator.analyze_files(
            paths,
            cwd=project.path,
            progress=partial(self._record_analyzer, file, state),
        )
        files.verify_unchanged(fingerprint, "request baseline capture")
        file.write_json(
            {
                **state,
                "status": "prepared",
                "findings": [asdict(item) for item in findings],
            }
        )
        return HookResult(HookStatus.PREPARED, "Immutable request baseline captured")

    def _pending(self, project: ProjectSettings, file: AtomicFile) -> dict | None:
        if file.path.exists():
            state = file.read_json()
            if state.get("status") == "prepared":
                request_findings(
                    state, self._settings.policy_identity, project.stop_attempts
                )
                return None
            capture_input(state, self._settings.policy_identity)
            return state
        state = {
            "schema_version": 1,
            "policy": self._settings.policy_identity,
            "status": "processing",
            "continuations": 0,
        }
        file.write_json(state)
        return state

    def _record_analyzer(self, file: AtomicFile, state: dict, name: str) -> None:
        state["analyzer"] = name
        file.write_json(state)

    def _verify(
        self, project: ProjectSettings, file: AtomicFile, scope: RetryScope
    ) -> HookResult:
        state = file.read_json()
        before = request_findings(
            state, self._settings.policy_identity, project.stop_attempts
        )
        files = ProjectFiles(project, self._orchestrator.input_suffixes)
        paths, fingerprint = files.snapshot()
        if state.get("last_failed_input") == fingerprint:
            return HookResult(
                HookStatus.CHECK_FAILED,
                "Project is unchanged since the last failed Stop; automatic correction stopped",
            )
        after = self._orchestrator.analyze_files(paths, cwd=project.path)
        regressions = self._policy.compare(before, after)
        files.verify_unchanged(fingerprint, "final verification")
        if not regressions:
            return HookResult(
                HookStatus.PASS,
                "Project has no regressions against the request baseline",
            )
        reason = build_reason(regressions)
        if state["continuations"] >= project.stop_attempts:
            return HookResult(
                HookStatus.CHECK_FAILED, "Stop correction limit reached\n" + reason
            )
        retry = self._record_failure(scope, file, state, fingerprint)
        return HookResult(HookStatus.CHECK_FAILED, reason, continue_agent=retry)

    def _record_failure(
        self, scope: RetryScope, file: AtomicFile, state: dict, fingerprint: str
    ) -> bool:
        retry = scope.load().consecutive_failed_attempts < self._settings.max_attempts
        if retry:
            state["continuations"] += 1
        state["last_failed_input"] = fingerprint
        file.write_json(state)
        return retry
