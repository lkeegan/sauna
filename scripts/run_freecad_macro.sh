#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MACRO="${1:?Usage: run_freecad_macro.sh path/to/macro.FCMacro}"
USER_CFG="/tmp/sauna-freecad-user.cfg"
SYSTEM_CFG="/tmp/sauna-freecad-system.cfg"
export XDG_CACHE_HOME="/tmp/sauna-freecad-cache"

cd "$PROJECT_DIR"

if command -v freecadcmd >/dev/null 2>&1; then
    exec freecadcmd --user-cfg "$USER_CFG" --system-cfg "$SYSTEM_CFG" "$MACRO"
fi

if command -v freecad >/dev/null 2>&1; then
    exec freecad --appimage-extract-and-run freecadcmd --user-cfg "$USER_CFG" --system-cfg "$SYSTEM_CFG" "$MACRO"
fi

echo "FreeCAD command not found. Add freecad or freecadcmd to PATH." >&2
exit 1

