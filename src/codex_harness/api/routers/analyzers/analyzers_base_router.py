from dataclasses import replace

from litestar import Controller

from codex_harness.checks.analyzers.analyzer_adapter import AnalyzerAdapter
from codex_harness.checks.analyzers.frontend.frontend_dependencies import (
    FrontendDependencies,
)
from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS
from codex_harness.checks.projects.project_settings import TOOL_LANGUAGES
from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.tool_environment import ToolEnvironment

from .analyzer import Analyzer
from .catalog import Catalog
from .catalog_request import CatalogRequest
from .schemas import CONFLICTS, TOOL_NAMES


class AnalyzersBaseRouter(Controller):
    DEPENDENCIES = FrontendDependencies

    def get_analyzers(
        self, project: ProjectContext, tools: ToolEnvironment, draft: CatalogRequest
    ) -> Catalog:
        settings = project.settings_for(draft)
        if draft.detected is not None and draft.language_overrides is not None:
            inherited = project.policy.defaults.resolve(
                project.root,
                {"language_overrides": draft.language_overrides},
                tuple(draft.detected),
            )
            settings = replace(settings, languages=inherited.languages)
        recommended = project.setup.recommended(
            settings.languages, global_scope=draft.global_scope
        )
        if draft.use_recommended:
            settings = replace(settings, analyzers=recommended)
        shared = project.setup.shared
        shared_root = str(shared.root) if draft.global_scope else None
        if shared_root is not None:
            settings = replace(settings, root=shared_root)
        dependencies = self.DEPENDENCIES(settings)
        manager, packages = (
            shared.dependencies(settings)
            if draft.global_scope
            else dependencies.dependency_plan()
        )
        return Catalog(
            languages=settings.languages,
            analyzers=[
                self._describe(
                    adapter, draft, dependencies, tools, adapter.name in recommended
                )
                for adapter in project.setup.tools.adapters
            ],
            packages=packages,
            manager=manager,
            shared_root=shared_root,
            conflict=manager is None and bool(packages),
        )

    def _describe(
        self,
        adapter: AnalyzerAdapter,
        draft: Draft,
        dependencies: FrontendDependencies,
        tools: ToolEnvironment,
        recommended: bool,
    ) -> Analyzer:
        settings = dependencies.settings
        name = adapter.name
        languages = TOOL_LANGUAGES.get(name, ("python",))
        versions = tools.dependency_versions(name, dependencies, draft.python)
        missing = [key for key, value in versions.items() if not value]
        available = adapter.available(settings.path)
        if name == "ruff" and available and ("ruff" in missing):
            missing.remove("ruff")
        return Analyzer(
            id=name,
            name=TOOL_NAMES[name],
            languages=languages,
            version=versions.get("typescript" if name == "tsc" else name),
            available=available and (not missing),
            has_rules=name in CONFIGURATIONS or name == "eslint",
            applicable=not set(languages).isdisjoint(settings.languages),
            recommended=recommended,
            dependencies=versions,
            missing=missing,
            conflicts=() if draft.global_scope else CONFLICTS.get(name, ()),
        )
