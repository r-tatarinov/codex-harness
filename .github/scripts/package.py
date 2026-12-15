import importlib
import sys

importlib.import_module("codex_harness.hooks.runtime")
assert not {"litestar", "uvicorn", "pydantic"}.intersection(sys.modules)
