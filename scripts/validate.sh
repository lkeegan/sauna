#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec "$PROJECT_DIR/scripts/run_freecad_macro.sh" "$PROJECT_DIR/scripts/validate.FCMacro"

