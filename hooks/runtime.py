import os
from functools import partial
from pathlib import Path

from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.analyzers.registry import BUILTIN_ANALYZERS
from ..checks.config import CONFIG_PATH, HARNESS_ROOT
from ..checks.config.loader import ConfigurationLoader
from ..checks.config.transformations import project_settings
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
    def execute(self, raw: object, event_name: str) -> HookResult:
        request = event_name in {"UserPromptSubmit", "Stop"}
        if request:
            if not isinstance(raw, dict) or raw.get("hook_event_name") != event_name:
                raise ValueError("Invalid request hook event")
            event = raw
        else:
            event = validate_event(raw, event_name)
            if event["tool_name"] != "apply_patch":
                return HookResult(
                    HookStatus.NOT_APPLICABLE, "Tool is outside the apply_patch policy"
                )
        settings = ConfigurationLoader(CONFIG_PATH).load_for(
            Path(event["cwd"]), HARNESS_ROOT
        )
        retries = RetryStore(HARNESS_ROOT / "state", os.environ)
        orchestrator = AnalyzerOrchestrator(
            project_settings(settings) if request else settings,
            (cls() for cls in BUILTIN_ANALYZERS),
            project=request,
            verify=(
                None
                if settings.project is None
                else partial(
                    ProjectPolicy(settings.project.path, HARNESS_ROOT).verify,
                    settings.project,
                )
            ),
        )
        if request:
            return RequestGate(
                settings, retries, orchestrator, DefaultRegressionPolicy()
            ).execute(event, event_name)
        snapshots = SnapshotStore()
        if event_name == "PreToolUse":
            return PreToolHook(
                settings, retries, snapshots, orchestrator
            ).prepare_patch(event)
        checker = SnapshotChecker(
            orchestrator,
            DefaultRegressionPolicy(),
            snapshots,
        )
        return PostToolHook(settings, retries, snapshots, checker).process_patch(event)

    def record_error(self, raw: object, event_name: str) -> None:
        event = validate_event(raw, event_name)
        if event["tool_name"] != "apply_patch":
            return
        settings = ConfigurationLoader(CONFIG_PATH).load_for(
            Path(event["cwd"]), HARNESS_ROOT
        )
        scope = RetryStore(HARNESS_ROOT / "state", os.environ).scope(event)
        with scope.locked():
            state = scope.load()
            operations = OperationStore(scope, SnapshotStore())
            previous = operations.get(state, event, settings)
            if previous is not None and previous.completed:
                return
            operations.save(
                state,
                event,
                settings,
                HookResult(
                    HookStatus.HARNESS_ERROR,
                    "Verification did not complete; start a new operation",
                ),
                previous.files if previous else {},
                completed=event_name == "PostToolUse",
            )
