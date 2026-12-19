set -eu
bash .github/scripts/install-wheel.sh init,pwa
home=$(mktemp -d)
trap 'rm -rf -- "$home"' EXIT
export HOME="$home"
export CODEX_HOME="$HOME/.codex"
python -I .github/scripts/api.py
python -I .github/scripts/chat_smoke.py
