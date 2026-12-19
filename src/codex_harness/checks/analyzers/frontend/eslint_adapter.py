from codex_harness.checks.analyzers.frontend.frontend_analyzer import FrontendAnalyzer
from codex_harness.checks.projects.project_settings import SCRIPT_SUFFIXES


class EslintAdapter(FrontendAnalyzer):
    name = "eslint"
    suffixes = frozenset[str]().union(*SCRIPT_SUFFIXES.values())
