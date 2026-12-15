set -eu
python -m pip install build
python -m build
python -m pip install dist/*.whl
codex-harness --help
codex-harness --version
python -I .github/scripts/package.py
