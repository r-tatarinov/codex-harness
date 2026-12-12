from litestar import Controller

from ...context import ProjectContext
from ...project_schema import Draft, PythonConfig
from ...project_values import validate_python
from .catalog import RuleCatalog
from .frontend import frontend_limits, frontend_rules
from .python import python_rules
from .schemas import Rule


class RulesBaseRouter(Controller):
    def get_rules(
        self, project: ProjectContext, catalog: RuleCatalog, draft: Draft
    ) -> list[Rule]:
        validate_python(draft)
        settings = project.settings_for(draft)
        catalog.validate(project, settings, global_scope=draft.global_scope)
        groups = catalog.groups[settings.profile]
        python = catalog.defaults
        limits = {}
        rules = {}
        defaults = project.policy.defaults
        if defaults.enabled and not draft.global_scope:
            python = PythonConfig.model_validate(project.loader.merged_values())
            shared = defaults.load(project.root)
            limits = shared.limits
            if settings.profile == "custom":
                rules = shared.rules
        return [
            *python_rules(draft.python, python, catalog.descriptions),
            *frontend_limits(settings, groups, limits),
            *frontend_rules(settings, groups, rules),
        ]
