from litestar import Controller

from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.python_config import PythonConfig

from .frontend_rules import FrontendRules
from .python_rules import PythonRules
from .rule import Rule
from .rule_catalog import RuleCatalog


class RulesBaseRouter(Controller):
    PYTHON = PythonRules
    FRONTEND = FrontendRules

    def get_rules(
        self, project: ProjectContext, catalog: RuleCatalog, draft: Draft
    ) -> list[Rule]:
        draft.python.validated_values()
        settings = project.settings_for(draft)
        catalog.validate(project, settings, global_scope=draft.global_scope)
        groups = catalog.groups[settings.profile]
        python = catalog.defaults
        limits = {}
        rules = {}
        defaults = project.policy.defaults
        if defaults.enabled and (not draft.global_scope):
            python = PythonConfig.model_validate(project.loader.merged_values())
            shared = defaults.load(project.root)
            limits = shared.limits
            if settings.profile == "custom":
                rules = shared.rules
        python_rules = self.PYTHON(draft.python)
        frontend = self.FRONTEND(settings)
        return [
            *python_rules.rules(python, catalog.descriptions),
            *frontend.limits(groups, limits),
            *frontend.rules(groups, rules),
        ]
