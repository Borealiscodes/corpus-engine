#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PREVIEW="$(mktemp -d)"
PORT="${1:-8000}"

trap 'rm -rf "$PREVIEW"' EXIT

cp -as "$ROOT/observatory/." "$PREVIEW/"

mkdir -p "$PREVIEW/catalogue"
cp -as "$ROOT/catalogue/." "$PREVIEW/catalogue/"

printf '\nResearch Observatory\n'
printf 'http://127.0.0.1:%s/\n\n' "$PORT"

python3 -m http.server "$PORT" \
    --bind 127.0.0.1 \
    --directory "$PREVIEW"
