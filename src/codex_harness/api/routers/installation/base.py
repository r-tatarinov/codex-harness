import secrets

from litestar import Controller
from litestar.exceptions import HTTPException

from ....checks.analyzers.frontend.installation import LOCKFILES
from ....checks.config import CONFIG_PATH
from ....checks.config.serialization import ConfigurationWriter
from ....checks.projects.schema import ProjectSettings
from ....installation_schema import InstallationOptions, InstallationPlan
from ...context import ProjectContext
from ...environment import ToolEnvironment
from ...project_schema import Draft
from ...state import Preview
from ..analyzers.schemas import LANGUAGES
from ..rules.catalog import RuleCatalog
from .schemas import Confirmation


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
            python_config=python_text,
            install_deps=draft.install_deps,
            package_manager=draft.package_manager,
            disable=draft.disable,
        )
        plan = project.setup.plan(settings, options)
        self._check_revision(
            project, draft, "Configuration changed while preparing the plan"
        )
        preview = self._describe(plan, python_text is not None, tools)
        project.review = preview, plan, draft
        return preview

    def confirm_installation(
        self, project: ProjectContext, payload: Confirmation
    ) -> tuple[InstallationPlan, Draft]:
        review = project.review
        if not review or review[0].id != payload.id:
            raise HTTPException(
                status_code=409, detail="Preview expired. Review the current plan."
            )
        preview, plan, draft = review
        self._check_permissions(preview, payload)
        if draft.global_scope and not payload.confirm_global:
            raise ValueError(
                "Confirm global settings and execution in trusted Codex projects"
            )
        project.review = None
        self._check_revision(
            project, draft, "Configuration changed. Review the current plan."
        )
        return plan, draft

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
        if not settings.languages or (
            not settings.analyzers and project.setup.recommended(settings.languages)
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
        self, plan: InstallationPlan, edits_python: bool, tools: ToolEnvironment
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
            requires_execution=not (plan.options.disable or plan.options.global_scope),
            changes_python=python_path in plan.changes
            and (plan.previous[python_path] is not None or edits_python),
        )

    def _warnings(self, plan: InstallationPlan) -> list[str]:
        if plan.options.disable or plan.options.global_scope:
            return []
        languages = set(plan.settings.languages)
        if any(
            languages.isdisjoint(LANGUAGES.get(name, ("python",)))
            for name in plan.settings.analyzers
        ):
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

    def _check_permissions(self, preview: Preview, payload: Confirmation) -> None:
        if preview.blockers:
            raise ValueError("Resolve preview blockers before applying")
        if preview.requires_execution and not payload.allow_execution:
            raise ValueError("Confirm execution of the selected project tools")
        if preview.changes_python and not payload.confirm_python:
            raise ValueError("Confirm global Python configuration changes")
