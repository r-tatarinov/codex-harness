set -eu
extras=$1
set -- dist/*.whl
python -m pip install "${1}[$extras]"
python -m pip check
