from .project_settings import SCRIPT_SUFFIXES

NUXT_CONFIG_SUFFIXES = SCRIPT_SUFFIXES["javascript"] | SCRIPT_SUFFIXES["typescript"]

EXCLUDED_DIRECTORIES = frozenset(
    {
        ".git",
        "node_modules",
        ".nuxt",
        ".output",
        "dist",
        "build",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        ".tox",
        ".nox",
        ".playwright-mcp",
        "playwright-report",
        "test-results",
    }
)

POLICY_FILES = frozenset(
    {
        "harness.toml",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "hooks.json",
        "config.toml",
        ".prettierignore",
        ".editorconfig",
        ".eslintignore",
        "pyproject.toml",
        "setup.cfg",
        ".flake8",
        ".pylintrc",
        "pylintrc",
        "mypy.ini",
        ".mypy.ini",
        "ruff.toml",
        ".ruff.toml",
        ".npmrc",
        ".yarnrc.yml",
    }
)

POLICY_PREFIXES = (
    "tsconfig",
    "eslint.config",
    ".eslintrc",
    ".prettierrc",
    "prettier.config",
    "nuxt.config",
)

PROTECTED_INPUT_FILES = POLICY_FILES | {"tox.ini", "pylintrc.toml", ".pylintrc.toml"}
