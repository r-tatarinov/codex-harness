#!/bin/sh
set -eu
location=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=
for candidate in "${HARNESS_PYTHON:-}" python3 python3.14 python3.13 python3.12 "$HOME/.pyenv/shims/python3" "$HOME/.local/bin/python3"; do
    if [ -n "$candidate" ] && command -v "$candidate" >/dev/null 2>&1 && "$candidate" -I -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)' >/dev/null 2>&1; then
        python=$candidate
        break
    fi
done
if [ -z "$python" ]; then
    printf '%s\n' 'Codex Harness setup requires an existing Python 3.12 or newer. Python and Node.js are not installed automatically.' >&2
    exit 1
fi
interactive=true
for option in "$@"; do
    case "$option" in --yes|--preview) interactive=false ;; esac
done
if "$interactive" && [ ! -t 0 ]; then
    if command -v x-terminal-emulator >/dev/null 2>&1; then
        exec x-terminal-emulator -e "$python" -I "$location/setup.pyz" "$@"
    fi
    printf '%s\n' 'Open this installer in a terminal to review and approve its plan.' >&2
    exit 1
fi
exec "$python" -I "$location/setup.pyz" "$@"
