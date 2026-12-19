import os
from functools import partial

from codex_harness.hooks.validation import HookInput

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.analyzers.registry import BUILTIN_ANALYZERS
from ..checks.config import CONFIG_PATH, HARNESS_ROOT, QualityConfig
from ..checks.config.loader import ConfigurationLoader
from ..checks.projects.global_policy import GlobalPolicy
from ..checks.projects.policy import ProjectPolicy
from ..checks.regression import DefaultRegressionPolicy
from ..checks.snapshots import SnapshotChecker, SnapshotStore
from ..checks.storage import AtomicFile
from .guidance import EngineeringGuidance
from .operations import OperationStore
from .parsing import RequestBaseline
from .preparation import PreToolHook
from .request_gate import RequestGate
from .retry_state import RetryStore
from .schema import HookResult, HookStatus
from .verification import PostToolHook


class HookRuntime:
    LOADER = ConfigurationLoader
    BASELINE = RequestBaseline

    def __init__(self) -> None:
        self._root = HARNESS_ROOT
        self._input = HookInput()
        self._retries = RetryStore(self._root / "state", os.environ)
        self._snapshots = SnapshotStore()
        self._policy = DefaultRegressionPolicy()
        self._guidance = EngineeringGuidance(self._root / "state" / "guidance")
        self.context = ""

    def execute(self, raw: object, event_name: str) -> HookResult:
        self.context = ""
        event = self._input.validate_event(raw, event_name)
        if event is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE, "Tool is outside the apply_patch policy"
            )
        defaults = GlobalPolicy(self._root)
        if defaults.enabled and defaults.trusted_root(event["cwd"]) is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE,
                "Global checks require a trusted project in Codex config.toml",
            )
        request = event_name in {"UserPromptSubmit", "Stop"}
        settings = self._settings(event)
        if event_name == "SessionStart":
            result = self._compacted(event, settings)
            if result.status == HookStatus.PREPARED:
                self.context = self._guidance.context(event)
            return result
        orchestrator = self._orchestrator(settings, request)
        if request:
            gate = RequestGate(settings, self._retries, orchestrator, self._policy)
            result = gate.execute(event, event_name)
            if (
                event_name == "UserPromptSubmit"
                and result.status == HookStatus.PREPARED
            ):
                scope = self._retries.scope(event)
                self.context = self._guidance.context(
                    event, (settings.policy_identity, scope.path.name)
                )
            return result
        if event_name == "PreToolUse":
            before = PreToolHook(settings, self._retries, self._snapshots, orchestrator)
            return before.prepare_patch(event)
        checker = SnapshotChecker(orchestrator, self._policy, self._snapshots)
        after = PostToolHook(settings, self._retries, self._snapshots, checker)
        return after.process_patch(event)

    def _compacted(self, event: dict, settings: QualityConfig) -> HookResult:
        if (
            event.get("source") != "compact"
            or settings.project is None
            or not settings.enabled_tools
        ):
            return HookResult(
                HookStatus.NOT_APPLICABLE, "No project request gate configured"
            )
        key = self._guidance.baseline(event, settings.policy_identity)
        if key is None:
            return HookResult(HookStatus.NOT_APPLICABLE, "No prepared request baseline")
        scope = self._retries.SCOPE(self._root / "state" / "retry" / key)
        with scope.locked():
            file = AtomicFile(scope.path / "request.json")
            if not file.path.exists():
                return HookResult(
                    HookStatus.NOT_APPLICABLE, "No prepared request baseline"
                )
            state = file.read_json()
            if state.get("status") != "prepared":
                return HookResult(
                    HookStatus.NOT_APPLICABLE, "No prepared request baseline"
                )
            baseline = self.BASELINE(settings.policy_identity)
            baseline.request_findings(state, settings.project.stop_attempts)
        return HookResult(
            HookStatus.PREPARED, "Engineering context restored after compaction"
        )

    def record_error(self, raw: object, event_name: str) -> None:
        event = self._input.validate_event(raw, event_name)
        if event is None:
            return
        settings = self._settings(event)
        scope = self._retries.scope(event)
        with scope.locked(blocking=False):
            state = scope.load()
            operations = OperationStore(scope, event, settings)
            previous = operations.get(state)
            if previous is not None and previous.completed:
                return
            operations.save(
                state,
                HookResult(
                    HookStatus.HARNESS_ERROR,
                    "Verification did not complete; start a new operation",
                ),
                previous.files if previous else {},
                completed=event_name == "PostToolUse",
            )

    def _settings(self, event: dict) -> QualityConfig:
        loader = self.LOADER(CONFIG_PATH)
        return loader.load_for(event["cwd"], self._root)

    def _orchestrator(
        self, settings: QualityConfig, request: bool
    ) -> AnalyzerOrchestrator:
        project = settings.project
        verify = None
        if project is not None:
            policy = ProjectPolicy(project.path, self._root)
            verify = partial(policy.verify, project, settings.policy_identity)
        return AnalyzerOrchestrator(
            settings.for_project() if request else settings,
            (cls() for cls in BUILTIN_ANALYZERS),
            project=request,
            verify=verify,
        )
