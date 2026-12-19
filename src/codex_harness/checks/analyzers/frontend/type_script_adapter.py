from codex_harness.checks.analyzers.frontend.frontend_analyzer import FrontendAnalyzer
from codex_harness.checks.projects.project_settings import SCRIPT_SUFFIXES


class TypeScriptAdapter(FrontendAnalyzer):
    name = "tsc"
    suffixes = SCRIPT_SUFFIXES["typescript"]
    project_only = True
    project_priority = 0
