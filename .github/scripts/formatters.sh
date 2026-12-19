set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
home=$(mktemp -d)
trap 'rm -rf -- "$home"' EXIT
export HOME="$home" USERPROFILE="$home" CODEX_HOME="$home/.codex" XDG_CONFIG_HOME="$home/.config"
cd "$home"
python -I "$root/.github/scripts/formatter_smoke.py" "$root/frontend" "$home"
