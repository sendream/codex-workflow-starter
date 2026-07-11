#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
ROOT=$(CDPATH= cd "$SCRIPT_DIR/../.." && pwd)
. "$SCRIPT_DIR/portable.sh"
STATE_DIR="$ROOT/.agent-state/flags"
LEGACY_STATE_DIR="$ROOT/.agents/state"
LAST_FILE="$STATE_DIR/workflow-smoke.last"
LEGACY_LAST_FILE="$LEGACY_STATE_DIR/workflow-smoke.last"
DIRTY_FLAG="$STATE_DIR/workflow-dirty.flag"
LEGACY_DIRTY_FLAG="$LEGACY_STATE_DIR/workflow-dirty.flag"
MODE="${1:-report}"

mkdir -p "$STATE_DIR"

asset_count=0
scan_failed=0
newer_asset=""

scan_file() {
  path=$1
  [ -f "$path" ] || return 0
  asset_count=$((asset_count + 1))
  if [ -n "${last_file:-}" ] && find "$path" -prune -newer "$last_file" -print | grep -q .; then
    newer_asset=$path
  fi
}

scan_dir() {
  dir=$1
  [ -d "$dir" ] || return 0
  listing=$(mktemp)
  if ! find "$dir" -type f -print > "$listing" 2>/dev/null; then
    scan_failed=1
    rm -f "$listing"
    return 0
  fi
  if [ -s "$listing" ]; then
    asset_count=$((asset_count + 1))
  fi
  rm -f "$listing"
  if [ -n "${last_file:-}" ]; then
    newer=$(mktemp)
    if ! find "$dir" -type f -newer "$last_file" -print > "$newer" 2>/dev/null; then
      scan_failed=1
    elif [ -s "$newer" ]; then
      newer_asset=$dir
    fi
    rm -f "$newer"
  fi
}

if [ -f "$DIRTY_FLAG" ]; then
  reason="workflow dirty flag exists"
  dirty=1
elif [ -f "$LAST_FILE" ]; then
  last_file="$LAST_FILE"
elif [ -f "$LEGACY_DIRTY_FLAG" ]; then
  reason="legacy workflow dirty flag exists without a current success marker"
  dirty=1
elif [ -f "$LEGACY_LAST_FILE" ]; then
  last_file="$LEGACY_LAST_FILE"
else
  reason="no successful workflow smoke marker"
  dirty=1
  last_file=""
fi

if [ "${last_file:-}" ]; then
  reason="workflow assets are clean"
  dirty=0
fi

scan_file "$ROOT/AGENTS.md"
scan_file "$ROOT/.codex/hooks.json"
scan_dir "$ROOT/.agents/references"
scan_dir "$ROOT/.agents/skills"
scan_dir "$ROOT/.agents/templates"
scan_dir "$ROOT/.agents/evals"
scan_dir "$ROOT/.agents/scripts"

if [ "$scan_failed" -eq 1 ]; then
  reason="workflow assets could not be read"
  dirty=1
elif [ "$asset_count" -eq 0 ]; then
  reason="no workflow assets found"
  dirty=1
elif [ -n "$newer_asset" ]; then
  reason="$newer_asset contains workflow assets newer than the last workflow smoke"
  dirty=1
fi

if [ "$dirty" -eq 1 ] && [ "$MODE" = "--mark" ]; then
  printf '%s %s\n' "$(workflow_utc_now)" "$reason" > "$DIRTY_FLAG"
fi

if [ "$dirty" -eq 0 ] && [ "$MODE" = "--mark" ]; then
  rm -f "$DIRTY_FLAG"
fi

if [ "$dirty" -eq 0 ]; then
  rm -f "$LEGACY_DIRTY_FLAG" 2>/dev/null || true
fi

if [ "$MODE" != "--quiet" ]; then
  printf '%s\n' "$reason"
fi

if [ "$dirty" -eq 1 ]; then
  exit 0
fi

exit 1
