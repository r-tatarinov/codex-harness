from dataclasses import replace

from litestar import Controller

from ....checks.analyzers.base import AnalyzerAdapter
from ....checks.analyzers.catalog import CONFIGURATIONS
from ....checks.analyzers.frontend.installation import dependency_plan
from ....checks.analyzers.registry import BUILTIN_ANALYZERS
from ....checks.projects.schema import ProjectSettings
from ...context import ProjectContext
from ...environment import ToolEnvironment
from ...project_schema import Draft
from .schemas import CONFLICTS, LANGUAGES, TOOL_NAMES, Analyzer, Catalog, CatalogRequest


class AnalyzersBaseRouter(Controller):
    def get_analyzers(
        self, project: ProjectContext, tools: ToolEnvironment, draft: CatalogRequest
    ) -> Catalog:
        settings = project.settings_for(draft)
        recommended = project.setup.recommended(
            settings.languages, global_scope=draft.global_scope
        )
        if draft.use_recommended:
            settings = replace(settings, analyzers=recommended)
        shared_root = None
        if draft.global_scope:
            shared = project.setup.shared
            shared_root = str(shared.root)
            settings = replace(settings, root=shared_root)
            manager, packages = shared.dependencies(settings)
        else:
            manager, packages = dependency_plan(settings)
        return Catalog(
            analyzers=[
                self._describe(cls(), draft, settings, tools, cls.name in recommended)
                for cls in BUILTIN_ANALYZERS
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
        settings: ProjectSettings,
        tools: ToolEnvironment,
        recommended: bool,
    ) -> Analyzer:
        name = adapter.name
        languages = LANGUAGES.get(name, ("python",))
        versions = tools.dependency_versions(name, settings, draft.python)
        missing = [key for key, value in versions.items() if not value]
        available = adapter.available(settings.path)
        if name == "ruff" and available and "ruff" in missing:
            missing.remove("ruff")
        return Analyzer(
            id=name,
            name=TOOL_NAMES[name],
            languages=languages,
            version=versions.get("typescript" if name == "tsc" else name),
            available=available and not missing,
            has_rules=name in CONFIGURATIONS or name == "eslint",
            applicable=not set(languages).isdisjoint(settings.languages),
            recommended=recommended,
            dependencies=versions,
            missing=missing,
            conflicts=() if draft.global_scope else CONFLICTS.get(name, ()),
        )
