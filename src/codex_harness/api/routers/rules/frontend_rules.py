from collections.abc import Iterator

from codex_harness.checks.projects.project_settings import (
    METRIC_LIMITS,
    ProjectSettings,
)

from .rule import Rule


class FrontendRules:
    def __init__(self, settings: ProjectSettings) -> None:
        self.settings = settings

    def limits(
        self, groups: dict[str, dict[str, list]], inherited: dict
    ) -> Iterator[Rule]:
        available = self.thresholds(groups["javascript"]) | inherited
        languages = (*groups, "nuxt")
        for key in METRIC_LIMITS:
            if key not in self.settings.limits and (
                key in self.settings.rules or key not in available
            ):
                continue
            default = available.get(key)
            yield Rule(
                code=key,
                key=key,
                analyzer="eslint",
                scope="project",
                languages=languages,
                section="limits",
                kind="number",
                default=default,
                value=self.settings.limits.get(key, default),
                enabled=True,
                modified=key in self.settings.limits
                and self.settings.limits[key] != inherited.get(key),
                mandatory=True,
            )

    def rules(
        self, groups: dict[str, dict[str, list]], inherited: dict
    ) -> Iterator[Rule]:
        rules = {
            key: value for table in groups.values() for key, value in table.items()
        }
        for key in sorted(rules.keys() | self.settings.rules.keys()):
            metric = key in METRIC_LIMITS or key == "@typescript-eslint/max-params"
            if metric and key not in self.settings.rules:
                continue
            default = inherited.get(key, rules.get(key))
            targets = tuple((name for name, table in groups.items() if key in table))
            if "vue" in targets:
                targets += ("nuxt",)
            value = self.settings.rules.get(key, default)
            yield Rule(
                code=key,
                key=key,
                analyzer="eslint",
                scope="project",
                languages=targets or self.settings.languages,
                section="rules",
                kind="readonly" if default is None or metric else "eslint",
                default=default,
                value=value,
                enabled=self.severity(value) > 0,
                modified=key in self.settings.rules and value != inherited.get(key),
                mandatory=False,
            )

    @staticmethod
    def thresholds(rules: dict) -> dict[str, int]:
        limits = {}
        for key in METRIC_LIMITS:
            if key in rules and rules[key][0]:
                setting = rules[key][1]
                limits[key] = setting["max"] if isinstance(setting, dict) else setting
        return limits

    @staticmethod
    def active_rules(manifest: dict) -> dict[str, dict[str, list]]:
        groups = {".js": "javascript", ".ts": "typescript", ".vue": "vue"}
        return {
            groups[extension]: {
                key: value for key, value in data["rules"].items() if value[0]
            }
            for extension, data in manifest.items()
        }

    @staticmethod
    def severity(value: object) -> int:
        if isinstance(value, list):
            if not value:
                raise ValueError("An ESLint rule needs a severity")
            value = value[0]
        if type(value) is int and value in (0, 1, 2):
            return value
        if isinstance(value, str) and value in ("off", "warn", "error"):
            return ("off", "warn", "error").index(value)
        raise ValueError("Use ESLint severity off, warn or error")
