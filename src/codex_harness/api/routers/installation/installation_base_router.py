import secrets

from litestar import Controller
from litestar.exceptions import HTTPException

from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.checks.analyzers.frontend.packages import LOCKFILES
from codex_harness.checks.config import CONFIG_PATH
from codex_harness.checks.config.configuration_writer import ConfigurationWriter
from codex_harness.checks.projects.project_settings import ProjectSettings
from codex_harness.installation.installation_options import InstallationOptions
from codex_harness.installation.installation_plan import InstallationPlan
from codex_harness.workspace.draft import Draft
from codex_harness.workspace.preview import Preview
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.tool_environment import ToolEnvironment

from .installation_confirmation import InstallationConfirmation


class InstallationBaseRouter(Controller):
    writer = ConfigurationWriter()

    def preview_installation(
        self,
        project: ProjectContext,
        catalog: RuleCatalog,
        tools: ToolEnvironment,
        draft: Draft,
    ) -> Preview:
        project.review = None
        self._check_revision(
            project, draft, "Configuration changed. Reload before reviewing."
        )
        settings, python_text = self._validate_draft(project, catalog, draft)
        options = InstallationOptions(
            global_scope=draft.global_scope,
            language_overrides=draft.language_overrides,
            python_config=python_text,
            install_deps=draft.install_deps,
            package_manager=draft.package_manager,
            disable=draft.disable,
        )
        plan = project.setup.plan(settings, options)
        self._check_revision(
            project, draft, "Configuration changed while preparing the plan"
        )
        actions = project.setup.required_actions(plan)
        preview = self._describe(plan, actions, tools)
        project.review = preview, plan, draft
        return preview

    def confirm_installation(
        self, project: ProjectContext, payload: InstallationConfirmation
    ) -> tuple[Preview, InstallationPlan, Draft]:
        review = project.review
        if not review or review[0].id != payload.id:
            raise HTTPException(
                status_code=409, detail="Preview expired. Review the current plan."
            )
        preview, _, draft = review
        if (payload.action == "packages") != draft.install_deps or (
            payload.action == "disable"
        ) != draft.disable:
            raise ValueError("Action does not match preview")
        self._check_permissions(preview, payload)
        if draft.global_scope and not payload.confirm_global:
            raise ValueError(
                "Confirm global settings and execution in trusted Codex projects"
            )
        project.review = None
        self._check_revision(
            project, draft, "Configuration changed. Review the current plan."
        )
        return review

    def _check_revision(
        self, project: ProjectContext, draft: Draft, message: str
    ) -> None:
        if project.revision() != draft.revision:
            raise HTTPException(status_code=409, detail=message)

    def _validate_draft(
        self, project: ProjectContext, catalog: RuleCatalog, draft: Draft
    ) -> tuple[ProjectSettings, str | None]:
        settings = project.settings_for(draft)
        if draft.disable:
            return settings, None
        if (not settings.languages and draft.language_overrides is None) or (
            not settings.active_analyzers
            and project.setup.recommended(settings.languages)
        ):
            raise ValueError("Select a project stack and at least one analyzer")
        catalog.validate(project, settings, global_scope=draft.global_scope)
        python = draft.python.validated_values()
        original = project.loader.merged_values()
        if not draft.global_scope:
            original = project.loader.mapping.merge(
                original, project.policy.python_overrides()
            )
        changed = python != original
        return settings, self.writer.dump(python) if changed else None

    def _describe(
        self, plan: InstallationPlan, actions: list[str], tools: ToolEnvironment
    ) -> Preview:
        files = []
        if plan.installs_packages and plan.package_manager:
            files = (
                [str(plan.shared_tools["root"])]
                if plan.shared_tools
                else ["package.json", LOCKFILES[plan.package_manager], "node_modules/"]
            )
        python_path = str(CONFIG_PATH)
        return Preview(
            id=secrets.token_urlsafe(24),
            diffs=plan.diffs,
            digest=None if files and not plan.shared_tools else plan.digest,
            packages=plan.packages,
            package_manager=plan.package_manager,
            warnings=self._warnings(plan),
            blockers=self._blockers(plan, tools),
            package_files=files,
            required_actions=actions,
            requires_execution="verify" in actions,
            changes_python=python_path in plan.changes
            and (
                plan.previous[python_path] is not None
                or plan.options.python_config is not None
            ),
        )

    def _warnings(self, plan: InstallationPlan) -> list[str]:
        if plan.options.disable or plan.options.global_scope:
            return []
        if plan.settings.active_analyzers != plan.settings.analyzers:
            return ["stack_mismatch"]
        return []

    def _blockers(self, plan: InstallationPlan, tools: ToolEnvironment) -> list[str]:
        if plan.options.disable:
            return [] if plan.changes else ["no_local_hooks"]
        if not plan.settings.frontend_analyzers:
            return []
        blockers = []
        nuxt = plan.settings.path / "node_modules/nuxt/package.json"
        if (
            plan.settings.prepares_nuxt
            and not nuxt.is_file()
            and "nuxt" not in plan.packages
        ):
            blockers.append("missing_nuxt")
        if not tools.node:
            blockers.append("missing_node")
        if plan.packages and not plan.options.install_deps:
            blockers.append(
                "missing_shared_tools" if plan.shared_tools else "missing_dependencies"
            )
        if plan.installs_packages and plan.package_manager not in tools.managers:
            blockers.append("missing_manager")
        return blockers

    def _check_permissions(
        self, preview: Preview, payload: InstallationConfirmation
    ) -> None:
        if payload.action == "save" and preview.required_actions:
            return
        if preview.blockers:
            raise ValueError("Resolve preview blockers before applying")
        if payload.action == "packages":
            if not preview.package_files or not payload.allow_execution:
                raise ValueError("Confirm the dependency installation")
            return
        if preview.requires_execution and not payload.allow_execution:
            raise ValueError("Confirm execution of the selected project tools")
        if preview.changes_python and not payload.confirm_python:
            raise ValueError("Confirm global Python configuration changes")
