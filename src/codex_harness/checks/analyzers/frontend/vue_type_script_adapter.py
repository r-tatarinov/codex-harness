from codex_harness.checks.analyzers.frontend.type_script_adapter import (
    TypeScriptAdapter,
)
from codex_harness.checks.projects.project_settings import SCRIPT_SUFFIXES


class VueTypeScriptAdapter(TypeScriptAdapter):
    name = "vue-tsc"
    suffixes = TypeScriptAdapter.suffixes | SCRIPT_SUFFIXES["vue"]
