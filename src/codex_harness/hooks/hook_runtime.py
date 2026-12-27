import os
from functools import partial

from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.registry import BUILTIN_ANALYZERS
from codex_harness.checks.config import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.default_regression_policy import DefaultRegressionPolicy
from codex_harness.checks.projects.global_policy import GlobalPolicy
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.checks.snapshots import SnapshotChecker, SnapshotStore
from codex_harness.hooks.guidance.engineering_guidance import EngineeringGuidance
from codex_harness.hooks.operations.operation_store import OperationStore
from codex_harness.hooks.operations.post_tool_hook import PostToolHook
from codex_harness.hooks.operations.pre_tool_hook import PreToolHook
from codex_harness.hooks.retries.retry_store import RetryStore
from codex_harness.orchestration.profile_store import ProfileStore

from .hook_input import HookInput
from .hook_result import HookResult
from .hook_status import HookStatus
from .request_baseline import RequestBaseline
from .request_gate import RequestGate


class HookRuntime:
    ANALYZER_ORCHESTRATOR = AnalyzerOrchestrator
    DEFAULT_REGRESSION_POLICY = DefaultRegressionPolicy
    ENGINEERING_GUIDANCE = EngineeringGuidance
    GLOBAL_POLICY = GlobalPolicy
    HOOK_INPUT = HookInput
    OPERATION_STORE = OperationStore
    POST_TOOL_HOOK = PostToolHook
    PRE_TOOL_HOOK = PreToolHook
    PROJECT_POLICY = ProjectPolicy
    REQUEST_GATE = RequestGate
    RETRY_STORE = RetryStore
    SNAPSHOT_CHECKER = SnapshotChecker
    SNAPSHOT_STORE = SnapshotStore
    LOADER = ConfigurationLoader
    BASELINE = RequestBaseline
    PROFILES = ProfileStore

    def __init__(self) -> None:
        self._root = HARNESS_ROOT
        self._input = self.HOOK_INPUT()
        self._retries = self.RETRY_STORE(self._root / "state", os.environ)
        self._snapshots = self.SNAPSHOT_STORE()
        self._policy = self.DEFAULT_REGRESSION_POLICY()
        self._guidance = self.ENGINEERING_GUIDANCE(self._root / "state" / "guidance")
        self.context = ""

    def execute(self, raw: object, event_name: str) -> HookResult:
        self.context = ""
        event = self._input.validate_event(raw, event_name)
        if event is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE, "Tool is outside the apply_patch policy"
            )
        defaults = self.GLOBAL_POLICY(self._root)
        if defaults.enabled and defaults.trusted_root(event["cwd"]) is None:
            return HookResult(
                HookStatus.NOT_APPLICABLE,
                "Global checks require a trusted project in Codex config.toml",
            )
        settings = self._settings(event)
        if event_name == "SessionStart":
            return self._compacted(event, settings)
        if event_name in {"UserPromptSubmit", "Stop"}:
            return self._request(event, event_name, settings)
        orchestrator = self._orchestrator(settings, request=False)
        if event_name == "PreToolUse":
            before = self.PRE_TOOL_HOOK(
                settings, self._retries, self._snapshots, orchestrator
            )
            return before.prepare_patch(event)
        checker = self.SNAPSHOT_CHECKER(orchestrator, self._policy, self._snapshots)
        after = self.POST_TOOL_HOOK(settings, self._retries, self._snapshots, checker)
        return after.process_patch(event)

    def _request(
        self, event: dict, event_name: str, settings: QualityConfig
    ) -> HookResult:
        orchestrator = self._orchestrator(settings, request=True)
        gate = self.REQUEST_GATE(settings, self._retries, orchestrator, self._policy)
        result = gate.execute(event, event_name)
        if (
            event_name == "UserPromptSubmit"
            and result.status in {HookStatus.PREPARED, HookStatus.CHECK_UNAVAILABLE}
            and settings.enabled_tools
        ):
            scope = self._retries.scope(event)
            self._context(event, settings, (settings.policy_identity, scope.path.name))
        return result

    def _compacted(self, event: dict, settings: QualityConfig) -> HookResult:
        if (
            event.get("source") != "compact"
            or settings.project is None
            or not settings.enabled_tools
        ):
            return HookResult(
                HookStatus.NOT_APPLICABLE, "No project request gate configured"
            )
        key = self._guidance.request_scope(event, settings.policy_identity)
        missing = HookResult(HookStatus.NOT_APPLICABLE, "No matching guidance request")
        if key is None:
            return missing
        scope = self._retries.by_key(key)
        with scope.locked():
            try:
                state = scope.request.read_json()
            except FileNotFoundError:
                return missing
            baseline = self.BASELINE(settings.policy_identity)
            if not baseline.matches_policy(state):
                return missing
            if state.get("status") == "prepared":
                baseline.request_findings(state, settings.project.stop_attempts)
                result = HookResult(
                    HookStatus.PREPARED, "Engineering context checked after compaction"
                )
            elif state.get("status") == "unavailable":
                result = baseline.unavailable_result(state)
            else:
                return missing
        self._context(event, settings)
        return result

    def _context(
        self,
        event: dict,
        settings: QualityConfig,
        request: tuple[str, str] | None = None,
    ) -> None:
        self.context = self._guidance.context(event, request)
        if (
            not settings.project
            or event.get("agent_id")
            or os.environ.get("HARNESS_CHAT_ORCHESTRATION") == "1"
        ):
            return
        store = self.PROFILES(self._root)
        workspace = self._input.digest(str(settings.project.path))
        profile = store.load(workspace, event.get("session_id")).active
        if profile:
            self.context = "\n\n".join(filter(None, (profile.guidance(), self.context)))

    def record_error(self, raw: object, event_name: str) -> None:
        event = self._input.validate_event(raw, event_name)
        if event is None:
            return
        settings = self._settings(event)
        scope = self._retries.scope(event)
        with scope.locked(blocking=False):
            state = scope.load()
            operations = self.OPERATION_STORE(scope, event, settings)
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
            policy = self.PROJECT_POLICY(project.path, self._root)
            verify = partial(policy.verify, project, settings.policy_identity)
        return self.ANALYZER_ORCHESTRATOR(
            settings.for_project() if request else settings,
            (cls() for cls in BUILTIN_ANALYZERS),
            project=request,
            verify=verify,
        )
