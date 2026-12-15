set -eu
cd "$(dirname "$0")/../../frontend"
npm ci
npm run build
npm run lint
npm run typecheck
npm run format:check
