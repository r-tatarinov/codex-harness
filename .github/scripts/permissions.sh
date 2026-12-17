set -eu
npm install --prefix "$RUNNER_TEMP/codex" --no-audit --no-fund @openai/codex@0.178.0
printf '%s\n' "$RUNNER_TEMP/codex/node_modules/.bin" >> "$GITHUB_PATH"
