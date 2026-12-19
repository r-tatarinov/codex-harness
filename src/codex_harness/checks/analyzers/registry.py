from codex_harness.checks.analyzers.black.black_adapter import BlackAdapter
from codex_harness.checks.analyzers.flake8.flake8_adapter import Flake8Adapter
from codex_harness.checks.analyzers.frontend.eslint_adapter import EslintAdapter
from codex_harness.checks.analyzers.frontend.prettier_adapter import PrettierAdapter
from codex_harness.checks.analyzers.frontend.type_script_adapter import (
    TypeScriptAdapter,
)
from codex_harness.checks.analyzers.frontend.vue_type_script_adapter import (
    VueTypeScriptAdapter,
)
from codex_harness.checks.analyzers.mypy.mypy_adapter import MypyAdapter
from codex_harness.checks.analyzers.pylint.pylint_adapter import PylintAdapter
from codex_harness.checks.analyzers.ruff.ruff_adapter import RuffAdapter

from .analyzer_adapter import AnalyzerAdapter
from .formatter_adapter import FormatterAdapter

BUILTIN_ANALYZERS: tuple[type[AnalyzerAdapter], ...] = (
    RuffAdapter,
    Flake8Adapter,
    PylintAdapter,
    BlackAdapter,
    MypyAdapter,
    EslintAdapter,
    PrettierAdapter,
    TypeScriptAdapter,
    VueTypeScriptAdapter,
)

FORMATTERS: tuple[type[FormatterAdapter], ...] = (BlackAdapter, PrettierAdapter)
