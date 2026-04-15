#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

EXPECTED_GO="$TMP_DIR/taxonomy_generated.go"
EXPECTED_WEB="$TMP_DIR/taxonomy.json"

TAXONOMY_SOURCE="$ROOT_DIR/taxonomy.json" \
GO_OUTPUT="$EXPECTED_GO" \
WEB_OUTPUT="$EXPECTED_WEB" \
"$ROOT_DIR/scripts/sync_taxonomy.sh"

diff -u "$EXPECTED_GO" "$ROOT_DIR/internal/model/taxonomy_generated.go"
diff -u "$EXPECTED_WEB" "$ROOT_DIR/web/src/generated/taxonomy.json"

echo "taxonomy generated files are in sync"
