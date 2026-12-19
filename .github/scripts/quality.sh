set -eu
python -I .github/scripts/architecture_check.py
python -m ruff check src installers .github/scripts
python -m ruff format --check src installers .github/scripts
python -m black --check --target-version py312 src installers .github/scripts
python -m mypy --check-untyped-defs --follow-untyped-imports -p codex_harness
python -m mypy --check-untyped-defs --follow-untyped-imports installers/installer_builder.py .github/scripts
