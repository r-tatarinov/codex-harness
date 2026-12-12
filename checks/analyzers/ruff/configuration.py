from ...config.parsing import boolean, positive_integer
from ...config.schema import ToolConfig
from ..config_schema import ToolConfigSpec
from ..option_validation import target_version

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


def build_regular_options(config: ToolConfig) -> tuple[str, ...]:
    options: list[str] = []
    if not config.use_project_config:
        options.append("--isolated")
    for key in ("select", "extend_select", "ignore"):
        values = config.rules.get(key, ())
        if values:
            options.extend((f"--{key.replace('_', '-')}", ",".join(values)))
    options.extend(
        f"--{key.replace('_', '-')}={config.options[key]}"
        for key in ("target_version", "line_length")
        if key in config.options
    )
    preview = config.options.get("preview")
    if preview is not None:
        options.append("--preview" if preview else "--no-preview")
    explicit = config.options.get("explicit_preview_rules")
    if explicit is not None:
        options.extend(
            ("--config", f"lint.explicit-preview-rules={str(explicit).lower()}")
        )
    return tuple(options)


def build_metric_options(config: ToolConfig) -> tuple[str, ...]:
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
        options.extend(("--config", f"lint.{plugin}.{setting}={config.limits[code]}"))
    if "target_version" in config.options:
        options.append(f"--target-version={config.options['target_version']}")
    return tuple(options)
