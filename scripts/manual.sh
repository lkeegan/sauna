#!/usr/bin/env bash
# Draw output/assembly_manual.pdf from the current parameters. Needs matplotlib.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT
export SAUNA_GEOMETRY="$WORK_DIR/geometry.json"

"$PROJECT_DIR/scripts/run_freecad_macro.sh" "$PROJECT_DIR/scripts/export_geometry.FCMacro"
python3 "$PROJECT_DIR/src/build_manual.py" "$SAUNA_GEOMETRY" "$PROJECT_DIR/output/assembly_manual.pdf"
