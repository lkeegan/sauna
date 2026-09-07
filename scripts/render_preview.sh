#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

if ! command -v blender >/dev/null 2>&1; then
    echo "Blender command not found. Add blender to PATH." >&2
    exit 1
fi

exec blender --background --python "$PROJECT_DIR/src/render_preview.py"

