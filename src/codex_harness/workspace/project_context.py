import hashlib
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.checks.projects.project_settings import ProjectSettings
from codex_harness.doctor.harness_doctor import HarnessDoctor
from codex_harness.errors import OPERATION_ERRORS
from codex_harness.installation.hook_registration import HookRegistration
from codex_harness.installation.installation_plan import InstallationPlan
from codex_harness.installation.project_setup import ProjectSetup

from .diagnostics_report import DiagnosticsReport
from .draft import Draft
from .operation import Operation
from .preview import Preview
from .project_ref import ProjectRef


class ProjectContext:
    ATOMIC_FILE = AtomicFile
    PROJECT_SETUP = ProjectSetup

    def __init__(
        self,
        policy: ProjectPolicy,
        registration: HookRegistration,
        loader: ConfigurationLoader,
        doctor: HarnessDoctor,
    ) -> None:
        self.policy = policy
        self.hooks = registration
        self.loader = loader
        self.setup = self.PROJECT_SETUP(policy, registration, loader=loader)
        self._doctor = doctor
        self.root = policy.root
        self.global_scope = not policy.defaults.project_directory(self.root)
        self.ref = (
            ProjectRef(id="global", name="Global", root="")
            if self.global_scope
            else ProjectRef.from_root(self.root)
        )
        self.review: tuple[Preview, InstallationPlan, Draft] | None = None
        self._draft = self.ATOMIC_FILE(
            HARNESS_ROOT / "ui" / f"draft-{self.ref.id}.json"
        )
        self.operation = self._restore_draft()
        self.latest: DiagnosticsReport | None = None

    @property
    def configured(self) -> bool:
        return self.policy.defaults.enabled or (
            not self.global_scope and self.policy.project_config.is_file()
        )

    def _restore_draft(self) -> Operation:
        if not self._draft.path.is_file():
            return Operation()
        try:
            draft = Draft.model_validate_json(self._draft.read_text())
            self.settings_for(draft)
            draft.python.validated_values()
        except (OSError, ValueError):
            return Operation(status="failed", error="Cannot load the saved draft")
        if draft.revision != self.revision():
            return Operation(
                status="failed", error="Configuration changed since the draft was saved"
            )
        return Operation(pending_draft=draft, global_scope=self.global_scope)

    def settings_for(self, draft: Draft) -> ProjectSettings:
        if draft.global_scope != self.global_scope:
            raise ValueError("The draft does not match the active workspace")
        if draft.language_overrides is not None and (
            self.global_scope or not self.policy.defaults.enabled
        ):
            raise ValueError("Language overrides require global defaults")
        return self.policy.parser.parse_project(
            {"schema_version": 1, **draft.settings.model_dump()},
            global_scope=draft.global_scope,
        )

    def discard_installation(self) -> Operation:
        self._draft.path.unlink(missing_ok=True)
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
            if plan.installs_packages:
                self.save_draft(
                    draft.model_copy(
                        update={"revision": self.revision(), "install_deps": False}
                    )
                )
            else:
                self._draft.path.unlink(missing_ok=True)
                self.operation = self.operation.model_copy(
                    update={"status": "completed", "digest": digest}
                )
        except OPERATION_ERRORS as exc:
            error = str(exc)
        finally:
            if self.operation.status == "running":
                self.operation = self.operation.model_copy(
                    update={"status": "failed", "error": error}
                )

    def save_draft(self, draft: Draft) -> Operation:
        self._draft.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._draft.write_text(draft.model_dump_json())
        self.operation = Operation(pending_draft=draft, global_scope=self.global_scope)
        return self.operation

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
