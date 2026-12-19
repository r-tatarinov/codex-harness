TOOL_NAMES = {
    "ruff": "Ruff",
    "flake8": "Flake8",
    "black": "Black",
    "mypy": "MyPy",
    "pylint": "Pylint",
    "eslint": "ESLint",
    "prettier": "Prettier",
    "tsc": "TypeScript Compiler",
    "vue-tsc": "Vue TypeScript Compiler",
}

CONFLICTS = {"tsc": ("vue-tsc",), "vue-tsc": ("tsc",)}
