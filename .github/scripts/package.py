import importlib
import sys

importlib.import_module("codex_harness.checks.projects.project_settings")
importlib.import_module("codex_harness.hooks.hook_runtime")
assert not {"litestar", "uvicorn", "pydantic", "psutil"}.intersection(sys.modules)
