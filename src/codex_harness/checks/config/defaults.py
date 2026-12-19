from importlib import resources

DEFAULTS = resources.files("codex_harness").joinpath("defaults")
DEFAULT_CONFIG = DEFAULTS.joinpath("quality.toml")
ENGINEERING_GUIDELINES = DEFAULTS.joinpath("engineering.txt")
