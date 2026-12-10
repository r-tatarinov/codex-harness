from dataclasses import asdict

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.analyzers.schema import SourceDocument, ToolFinding
from ..checks.config.schema import QualityConfig
from ..checks.contracts import RegressionPolicy
from ..checks.projects.files import ProjectFiles
from ..checks.storage import AtomicFile
from .parsing import request_findings
from .presentation import build_reason
from .retry_state import RetryStore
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

    def analyze(self) -> list[ToolFinding]:
        project = self._settings.project
        if project is None:
            return []
        documents = tuple(
            SourceDocument(path, path.read_text(encoding="utf-8"), project.path)
            for path in ProjectFiles(project).sources()
            if self._orchestrator.applicable(path)
        )
        return self._orchestrator.analyze_documents(documents)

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
                return self._prepare(file)
            state = file.read_json()
            before = request_findings(
                state, self._settings.policy_identity, project.stop_attempts
            )
            files = ProjectFiles(project, self._orchestrator.input_suffixes)
            fingerprint = files.fingerprint()
            if state.get("last_failed_input") == fingerprint:
                return HookResult(
                    HookStatus.CHECK_FAILED,
                    "Project is unchanged since the last failed Stop; automatic correction stopped",
                )
            regressions = self._policy.compare(before, self.analyze())
            if files.fingerprint() != fingerprint:
                raise ValueError("Project changed during final verification")
            if not regressions:
                return HookResult(
                    HookStatus.PASS,
                    "Project has no regressions against the request baseline",
                )
            if state["continuations"] >= project.stop_attempts:
                return HookResult(
                    HookStatus.CHECK_FAILED,
                    "Stop correction limit reached\n" + build_reason(regressions),
                )
            retry_available = (
                scope.load().consecutive_failed_attempts < self._settings.max_attempts
            )
            if retry_available:
                state["continuations"] += 1
            state["last_failed_input"] = fingerprint
            file.write_json(state)
            return HookResult(
                HookStatus.CHECK_FAILED,
                build_reason(regressions),
                continue_agent=retry_available,
            )

    def _prepare(self, file: AtomicFile) -> HookResult:
        project = self._settings.project
        if project is None:
            raise ValueError("Project settings missing")
        if file.path.exists():
            request_findings(
                file.read_json(), self._settings.policy_identity, project.stop_attempts
            )
            return HookResult(HookStatus.PREPARED, "Existing request baseline retained")
        state = {
            "schema_version": 1,
            "policy": self._settings.policy_identity,
            "status": "processing",
            "continuations": 0,
        }
        file.write_json(state)
        files = ProjectFiles(project, self._orchestrator.input_suffixes)
        fingerprint = files.fingerprint()
        findings = self.analyze()
        if fingerprint != files.fingerprint():
            raise ValueError("Project changed during request baseline capture")
        file.write_json(
            {
                **state,
                "status": "prepared",
                "findings": [asdict(item) for item in findings],
            }
        )
        return HookResult(HookStatus.PREPARED, "Immutable request baseline captured")
