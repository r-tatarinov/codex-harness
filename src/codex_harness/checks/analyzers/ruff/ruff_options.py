from codex_harness.checks.analyzers.option_validation import target_version
from codex_harness.checks.analyzers.tool_config_spec import ToolConfigSpec
from codex_harness.checks.config.parsing import boolean, positive_integer
from codex_harness.checks.config.tool_config import ToolConfig

METRIC_SETTINGS = {
    "C901": ("mccabe", "max-complexity"),
    "PLR0912": ("pylint", "max-branches"),
    "PLR0915": ("pylint", "max-statements"),
    "PLR1702": ("pylint", "max-nested-blocks"),
}

METRIC_CODES = frozenset(METRIC_SETTINGS)

SPEC = ToolConfigSpec(
    rule_keys=frozenset({"select", "extend_select", "ignore"}),
    limit_keys=METRIC_CODES,
    options={
        "target_version": target_version,
        "line_length": positive_integer,
        "preview": boolean,
        "explicit_preview_rules": boolean,
    },
)


class RuffOptions:
    def __init__(self, config: ToolConfig) -> None:
        self.config = config

    def build_regular_options(self) -> tuple[str, ...]:
        options: list[str] = []
        if not self.config.use_project_config:
            options.append("--isolated")
        for key in ("select", "extend_select", "ignore"):
            values = self.config.rules.get(key, ())
            if values:
                options.extend((f"--{key.replace('_', '-')}", ",".join(values)))
        options.extend(
            f"--{key.replace('_', '-')}={self.config.options[key]}"
            for key in ("target_version", "line_length")
            if key in self.config.options
        )
        preview = self.config.options.get("preview")
        if preview is not None:
            options.append("--preview" if preview else "--no-preview")
        explicit = self.config.options.get("explicit_preview_rules")
        if explicit is not None:
            options.extend(
                ("--config", f"lint.explicit-preview-rules={str(explicit).lower()}")
            )
        return tuple(options)

    def build_metric_options(self) -> tuple[str, ...]:
        options = [
            "--isolated",
            "--ignore-noqa",
            "--config",
            "lint.preview=true",
            "--config",
            "lint.explicit-preview-rules=true",
            "--select",
            ",".join(METRIC_SETTINGS),
        ]
        for code, (plugin, setting) in METRIC_SETTINGS.items():
            options.extend(
                ("--config", f"lint.{plugin}.{setting}={self.config.limits[code]}")
            )
        if "target_version" in self.config.options:
            options.append(f"--target-version={self.config.options['target_version']}")
        return tuple(options)
