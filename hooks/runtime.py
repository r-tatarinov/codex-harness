import os
from functools import partial

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.analyzers.registry import BUILTIN_ANALYZERS
from ..checks.config import CONFIG_PATH, HARNESS_ROOT, QualityConfig
from ..checks.config.loader import ConfigurationLoader
from ..checks.config.transformations import project_settings
from ..checks.projects.global_policy import GlobalPolicy
from ..checks.projects.policy import ProjectPolicy
from ..checks.regression import DefaultRegressionPolicy
from ..checks.snapshots import SnapshotChecker, SnapshotStore
from .operations import OperationStore
from .preparation import PreToolHook
from .request_gate import RequestGate
from .retry_state import RetryStore
from .schema import HookResult, HookStatus
from .validation import validate_event
from .verification import PostToolHook


class HookRuntime:
    def __init__(self) -> None:
        self._root = HARNESS_ROOT
        self._retries = RetryStore(self._root / "state", os.environ)
        self._snapshots = SnapshotStore()
        self._policy = DefaultRegressionPolicy()

    def execute(self, raw: object, event_name: str) -> HookResult:
        event = validate_event(raw, event_name)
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
        orchestrator = self._orchestrator(settings, request)
        if request:
            gate = RequestGate(settings, self._retries, orchestrator, self._policy)
            return gate.execute(event, event_name)
        if event_name == "PreToolUse":
            before = PreToolHook(settings, self._retries, self._snapshots, orchestrator)
            return before.prepare_patch(event)
        checker = SnapshotChecker(orchestrator, self._policy, self._snapshots)
        after = PostToolHook(settings, self._retries, self._snapshots, checker)
        return after.process_patch(event)

    def record_error(self, raw: object, event_name: str) -> None:
        event = validate_event(raw, event_name)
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
        return ConfigurationLoader(CONFIG_PATH).load_for(event["cwd"], self._root)

    def _orchestrator(
        self, settings: QualityConfig, request: bool
    ) -> AnalyzerOrchestrator:
        project = settings.project
        verify = None
        if project is not None:
            policy = ProjectPolicy(project.path, self._root)
            verify = partial(policy.verify, project, settings.policy_identity)
        return AnalyzerOrchestrator(
            project_settings(settings) if request else settings,
            (cls() for cls in BUILTIN_ANALYZERS),
            project=request,
            verify=verify,
        )
