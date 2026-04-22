#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
ROOT=$(CDPATH= cd "$SCRIPT_DIR/../.." && pwd)
STATE_DIR="$ROOT/.agents/state"
LOCK_DIR="$STATE_DIR/workflow.lock"
DIRTY_FLAG="$STATE_DIR/workflow-dirty.flag"
LAST_FILE="$STATE_DIR/workflow-smoke.last"
LOG_FILE="$STATE_DIR/latest-smoke.log"
RUNNER="$ROOT/.agents/scripts/verify-workflow-smoke.sh"
DIRTY_CHECKER="$ROOT/.agents/scripts/check-workflow-dirty.sh"
STALE_CHECKER="$ROOT/.agents/scripts/graphify-stale-check.sh"
PLANNING_HOOK="$ROOT/.agents/scripts/planning-hook.py"
EVENT="${1:-}"

mkdir -p "$STATE_DIR"

# Codex hooks treat stdout as protocol output. Keep stdout empty unless we
# intentionally return valid hook JSON.
PAYLOAD_FILE=$(mktemp)
cat > "$PAYLOAD_FILE" || true

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  exit 0
fi

cleanup() {
  rm -f "$PAYLOAD_FILE"
  rmdir "$LOCK_DIR" 2>/dev/null || true
}

trap cleanup EXIT INT TERM

emit_planning_json() {
  if command -v python3 >/dev/null 2>&1 && [ -f "$PLANNING_HOOK" ]; then
    python3 "$PLANNING_HOOK" "$EVENT" "$ROOT" < "$PAYLOAD_FILE" || true
  fi
}

case "$EVENT" in
  session-start|user-prompt|post-bash)
    emit_planning_json
    exit 0
    ;;
  post-write)
    sh "$DIRTY_CHECKER" --mark >/dev/null 2>&1 || true
    emit_planning_json
    exit 0
    ;;
  stop)
    if [ -f "$STALE_CHECKER" ]; then
      sh "$STALE_CHECKER" --mark --quiet >/dev/null 2>&1 || true
    fi

    if [ -f "$DIRTY_FLAG" ] || sh "$DIRTY_CHECKER" --quiet >/dev/null 2>&1; then
      if sh "$RUNNER" >"$LOG_FILE" 2>&1; then
        date -Iseconds > "$LAST_FILE"
        rm -f "$DIRTY_FLAG"
      else
        printf '%s stop smoke failed\n' "$(date -Iseconds)" > "$DIRTY_FLAG"
      fi
    fi
    emit_planning_json
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
