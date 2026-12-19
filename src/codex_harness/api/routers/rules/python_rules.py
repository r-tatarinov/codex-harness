from collections.abc import Iterator
from collections.abc import Set as AbstractSet

from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS
from codex_harness.checks.analyzers.mypy.configuration import (
    FOLLOW_IMPORTS,
    NEGATIVE_FLAGS,
)
from codex_harness.checks.config.parsing import positive_integer
from codex_harness.workspace.python_config import PythonConfig

from .rule import Rule
from .schemas import Control, RuleSection

OPTION_CHOICES: dict[tuple[str, str], tuple[Control, tuple[str, ...]]] = {
    ("mypy", "follow_imports"): ("choice", FOLLOW_IMPORTS),
    ("mypy", "python_version"): ("choice", tuple(f"3.{n}" for n in range(10, 16))),
    ("pylint", "py_version"): ("choice", tuple(f"3.{n}" for n in range(9, 16))),
    ("black", "target_version"): ("list", tuple(f"py3{n}" for n in range(3, 16))),
    ("ruff", "target_version"): ("choice", tuple(f"py3{n}" for n in range(7, 16))),
}


class PythonRules:
    def __init__(self, config: PythonConfig) -> None:
        self.config = config

    def rules(
        self, defaults: PythonConfig, descriptions: dict[str, str]
    ) -> Iterator[Rule]:
        for name, section, keys in self._sections():
            current = getattr(self.config.tools[name], section) or {}
            original = getattr(defaults.tools[name], section) or {}
            for key in sorted(keys):
                kind, choices = self.python_control(name, section, key)
                default = original.get(key)
                value = current.get(key, default)
                yield Rule(
                    code=key,
                    key=key,
                    analyzer=name,
                    scope="python",
                    section=section,
                    languages=("python",),
                    kind=kind,
                    choices=choices,
                    default=default,
                    value=value,
                    enabled=bool(value),
                    modified=value != default,
                    mandatory=section == "limits",
                    inherits_when_off=kind == "switch"
                    and (
                        name == "black"
                        or (name == "mypy" and key not in NEGATIVE_FLAGS)
                    ),
                    description=descriptions.get(key),
                )

    @staticmethod
    def _sections() -> Iterator[tuple[str, RuleSection, AbstractSet[str]]]:
        for name, spec in CONFIGURATIONS.items():
            yield (name, "limits", spec.limit_keys)
            yield (name, "rules", spec.rule_keys)
            yield (name, "options", spec.options.keys())

    @staticmethod
    def python_control(
        name: str, section: RuleSection, key: str
    ) -> tuple[Control, tuple[str, ...]]:
        if section == "rules":
            return ("list", ())
        if section == "limits" or CONFIGURATIONS[name].options[key] is positive_integer:
            return ("number", ())
        return OPTION_CHOICES.get((name, key), ("switch", ()))
