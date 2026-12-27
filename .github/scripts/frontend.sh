set -eu
cd "$(dirname "$0")/../../frontend"
npm ci
if [ "${1:-}" = "--package" ]; then
    npm run build
else
    npm run build -- --outDir dist
fi
npm run lint
npm run typecheck
node ../.github/scripts/chat-window.mjs
npm run format:check
