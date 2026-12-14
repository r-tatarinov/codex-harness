#!/bin/sh
set -eu
location=$(CDPATH= cd -- "$(dirname -- "$0")/../Resources" && pwd)
PATH="$HOME/.local/bin:$HOME/.pyenv/shims:/opt/homebrew/bin:/usr/local/bin:$PATH"
export PATH
python=
for candidate in "${HARNESS_PYTHON:-}" python3 python3.14 python3.13 python3.12; do
    if [ -n "$candidate" ] && command -v "$candidate" >/dev/null 2>&1 && "$candidate" -I -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)' >/dev/null 2>&1; then
        python=$candidate
        break
    fi
done
if [ -z "$python" ]; then
    osascript -e 'display alert "Codex Harness Setup" message "An existing Python 3.12 or newer is required. Python and Node.js are not installed automatically." as critical'
    exit 1
fi
for option in "$@"; do
    case "$option" in --yes|--preview) exec "$python" -I "$location/setup.pyz" "$@" ;; esac
done
choice=$(osascript -e 'button returned of (display dialog "Include shared frontend analyzers? This downloads upstream npm packages under their own licenses, including Sonar Source-Available terms. Existing Node.js and npm are required. No project dependencies are changed." with title "Codex Harness Setup" buttons {"Cancel", "Python/UI only", "Include frontend tools"} default button "Python/UI only" cancel button "Cancel")') || exit 0
if [ "$choice" = 'Include frontend tools' ]; then
    set -- "$@" --frontend-tools
fi
plan=$(mktemp "${TMPDIR:-/tmp}/harness-install-plan.XXXXXX")
trap 'rm -f "$plan"' EXIT
if ! preview=$("$python" -I "$location/setup.pyz" --preview --plan-output "$plan" "$@" 2>&1); then
    osascript - "$preview" <<'APPLESCRIPT'
on run arguments
    display alert "Codex Harness Setup" message (item 1 of arguments) as critical
end run
APPLESCRIPT
    exit 1
fi
if ! osascript - "$preview" <<'APPLESCRIPT'
on run arguments
    display dialog (item 1 of arguments) with title "Review Codex Harness update" buttons {"Cancel", "Install"} default button "Install" cancel button "Cancel"
end run
APPLESCRIPT
then
    exit 0
fi
log=$(mktemp "${TMPDIR:-/tmp}/harness-desktop-install.XXXXXX")
osascript - "$log" <<'APPLESCRIPT'
on run arguments
    display notification ("Installation started. Progress log: " & item 1 of arguments) with title "Codex Harness Setup"
end run
APPLESCRIPT
if "$python" -I "$location/setup.pyz" --yes --approve-plan "$plan" "$@" >"$log" 2>&1; then
    osascript -e 'display dialog "Update completed. Open your existing Harness PWA icon. A previously disabled activator remains disabled." with title "Codex Harness Setup" buttons {"OK"} default button "OK"'
else
    osascript - "$log" <<'APPLESCRIPT'
on run arguments
    display alert "Codex Harness installation did not complete" message ("Inspect the actual installation log: " & item 1 of arguments) as critical
end run
APPLESCRIPT
    exit 1
fi
