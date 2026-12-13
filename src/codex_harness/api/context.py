import hashlib
from pathlib import Path

from ..checks.config import CONFIG_PATH
from ..checks.config.loader import ConfigurationLoader
from ..checks.projects.detection import StackDetector
from ..checks.projects.parsing import parse_project
from ..checks.projects.policy import ProjectPolicy
from ..checks.projects.schema import ProjectSettings
from ..doctor.service import HarnessDoctor
from ..errors import OPERATION_ERRORS
from ..hook_registration import HookRegistration
from ..installation_schema import InstallationPlan
from ..project_setup import ProjectSetup
from .project_schema import Draft, ProjectRef
from .project_values import reference
from .state import DiagnosticsReport, Operation, Preview


class ProjectContext:
    def __init__(
        self,
        policy: ProjectPolicy,
        registration: HookRegistration,
        detector: StackDetector,
        loader: ConfigurationLoader,
        doctor: HarnessDoctor,
    ) -> None:
        self.policy = policy
        self.hooks = registration
        self.loader = loader
        self.setup = ProjectSetup(policy, registration, detector, loader=loader)
        self.detector = detector
        self._doctor = doctor
        self.root = policy.root
        self.global_scope = not policy.defaults.project_directory(self.root)
        self.ref = (
            ProjectRef(id="global", name="Global", root="")
            if self.global_scope
            else reference(self.root)
        )
        self.review: tuple[Preview, InstallationPlan, Draft] | None = None
        self.operation = Operation()
        self.latest: DiagnosticsReport | None = None

    @property
    def configured(self) -> bool:
        return self.policy.defaults.enabled or (
            not self.global_scope and self.policy.project_config.is_file()
        )

    def settings_for(self, draft: Draft) -> ProjectSettings:
        if draft.global_scope != self.global_scope:
            raise ValueError("The draft does not match the active workspace")
        return parse_project(
            self.root,
            {"schema_version": 1, **draft.settings.model_dump()},
            global_scope=draft.global_scope,
        )

    def discard_installation(self) -> Operation:
        self.review = None
        self.operation = Operation()
        return self.operation

    def start_installation(self, plan: InstallationPlan) -> Operation:
        self.operation = Operation(
            status="running",
            steps=("preparation",),
            disable=plan.options.disable,
            global_scope=plan.options.global_scope,
        )
        return self.operation

    def apply_installation(self, plan: InstallationPlan, draft: Draft) -> None:
        self.latest = None
        error = None
        try:
            digest = self.setup.apply_plan(plan, self._record_step)
            self.operation = self._installation_result(digest, draft)
        except OPERATION_ERRORS as exc:
            error = str(exc)
        finally:
            if self.operation.status == "running":
                self.operation = self.operation.model_copy(
                    update={"status": "failed", "error": error}
                )

    def _installation_result(self, digest: str | None, draft: Draft) -> Operation:
        if draft.global_scope:
            return self.operation.model_copy(
                update={"status": "completed", "digest": digest}
            )
        if digest is not None:
            return self._diagnose_installation(digest)
        if self.operation.disable:
            return self.operation.model_copy(update={"status": "completed"})
        pending = draft.model_copy(
            update={"revision": self.revision(), "install_deps": False}
        )
        return Operation(
            status="completed", steps=self.operation.steps, pending_draft=pending
        )

    def _diagnose_installation(self, digest: str) -> Operation:
        self.operation = self.operation.model_copy(update={"digest": digest})
        self._record_step("diagnostics")
        report = self.diagnose()
        return self.operation.model_copy(
            update={"status": "completed", "report": report}
        )

    def _record_step(self, step: str) -> None:
        self.operation = self.operation.model_copy(
            update={"steps": (*self.operation.steps, step)}
        )

    def diagnose(self) -> DiagnosticsReport:
        report = self._doctor.run(None if self.global_scope else self.root)
        self.latest = DiagnosticsReport(result=report.status, checks=report.checks)
        return self.latest

    def project_root(self) -> Path:
        if self.global_scope:
            raise ValueError(
                "Select a project in the workspace menu or start with --cwd PATH"
            )
        return self.root

    def revision(self) -> str:
        digest = hashlib.sha256(self.ref.id.encode())
        paths = [CONFIG_PATH, self.policy.defaults.path, self.setup.global_hooks.target]
        if not self.global_scope:
            paths.extend((self.policy.project_config, self.hooks.target))
        for path in paths:
            if path.is_file():
                digest.update(b"1" + hashlib.sha256(path.read_bytes()).digest())
            else:
                digest.update(b"0")
        return digest.hexdigest()
