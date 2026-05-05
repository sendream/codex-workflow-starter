#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
ROOT=$(CDPATH= cd "$SCRIPT_DIR/../.." && pwd)
STATE_DIR="$ROOT/.agent-state/flags"
LEGACY_STATE_DIR="$ROOT/.agents/state"
LAST_FILE="$STATE_DIR/workflow-smoke.last"
LEGACY_LAST_FILE="$LEGACY_STATE_DIR/workflow-smoke.last"
DIRTY_FLAG="$STATE_DIR/workflow-dirty.flag"
LEGACY_DIRTY_FLAG="$LEGACY_STATE_DIR/workflow-dirty.flag"
MODE="${1:-report}"

mkdir -p "$STATE_DIR"

files_tmp=$(mktemp)
stats_tmp=$(mktemp)
trap 'rm -f "$files_tmp" "$stats_tmp"' EXIT INT TERM

append_file() {
  path=$1
  if [ -f "$path" ]; then
    printf '%s\n' "$path" >> "$files_tmp"
  fi
}

append_dir() {
  dir=$1
  if [ -d "$dir" ]; then
    find "$dir" -type f -print >> "$files_tmp"
  fi
}

append_file "$ROOT/AGENTS.md"
append_file "$ROOT/.codex/hooks.json"
append_dir "$ROOT/.agents/references"
append_dir "$ROOT/.agents/skills"
append_dir "$ROOT/.agents/templates"
append_dir "$ROOT/.agents/evals"
append_dir "$ROOT/.agents/scripts"

if [ ! -s "$files_tmp" ]; then
  reason="no workflow assets found"
  dirty=1
else
  while IFS= read -r path; do
    stat -c '%Y	%n' "$path" >> "$stats_tmp"
  done < "$files_tmp"

  newest_entry=$(sort -nr "$stats_tmp" | head -n 1)
  newest_epoch=$(printf '%s\n' "$newest_entry" | cut -f1)
  newest_path=$(printf '%s\n' "$newest_entry" | cut -f2-)

  if [ -f "$DIRTY_FLAG" ] || [ -f "$LEGACY_DIRTY_FLAG" ]; then
    reason="workflow dirty flag exists"
    dirty=1
  elif [ -f "$LAST_FILE" ]; then
    last_file="$LAST_FILE"
  elif [ -f "$LEGACY_LAST_FILE" ]; then
    last_file="$LEGACY_LAST_FILE"
  else
    reason="no successful workflow smoke marker"
    dirty=1
    last_file=""
  fi

  if [ "${last_file:-}" ]; then
    last_epoch=$(stat -c '%Y' "$last_file")
    if [ "$newest_epoch" -gt "$last_epoch" ]; then
      reason="$newest_path is newer than the last workflow smoke"
      dirty=1
    else
      reason="workflow assets are clean"
      dirty=0
    fi
  fi
fi

if [ "$dirty" -eq 1 ] && [ "$MODE" = "--mark" ]; then
  printf '%s %s\n' "$(date -Iseconds)" "$reason" > "$DIRTY_FLAG"
fi

if [ "$dirty" -eq 0 ] && [ "$MODE" = "--mark" ]; then
  rm -f "$DIRTY_FLAG"
  rm -f "$LEGACY_DIRTY_FLAG" 2>/dev/null || true
fi

if [ "$MODE" != "--quiet" ]; then
  printf '%s\n' "$reason"
fi

if [ "$dirty" -eq 1 ]; then
  exit 0
fi

exit 1
