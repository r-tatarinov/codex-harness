set -eu
script=$(cd "$(dirname "$0")" && pwd)/hook_smoke.py
home=$(mktemp -d)
trap 'rm -rf -- "$home"' EXIT
export HOME="$home" CODEX_HOME="$home/.codex"
mkdir "$home/project"
cd "$home/project"
echo 'value = 1' > probe.py
codex-harness init --languages python --analyzers ruff,flake8,black --non-interactive --yes
python -I "$script"

python -I "$(dirname "$script")/analyzer_smoke.py"
