set -eu
python -m ruff check checks hooks src installers .github/scripts
python -m ruff format --check checks hooks src installers .github/scripts
python -m black --check --target-version py312 checks hooks src installers .github/scripts
python -m mypy --check-untyped-defs --follow-untyped-imports -p codex_harness
python -m mypy --check-untyped-defs --follow-untyped-imports installers/builder.py .github/scripts
