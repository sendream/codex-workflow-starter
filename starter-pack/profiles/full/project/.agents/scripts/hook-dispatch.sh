#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
ROOT=$(CDPATH= cd "$SCRIPT_DIR/../.." && pwd)
. "$SCRIPT_DIR/portable.sh"
STATE_DIR="$ROOT/.agent-state/flags"
LEGACY_STATE_DIR="$ROOT/.agents/state"
LOCK_DIR="$STATE_DIR/workflow.lock"
LOCK_PID_FILE="$LOCK_DIR/pid"
LOCK_CREATED_FILE="$LOCK_DIR/created_at"
LOCK_STALE_SECONDS="${CODEX_WORKFLOW_LOCK_STALE_SECONDS:-600}"
DIRTY_FLAG="$STATE_DIR/workflow-dirty.flag"
LEGACY_DIRTY_FLAG="$LEGACY_STATE_DIR/workflow-dirty.flag"
LAST_FILE="$STATE_DIR/workflow-smoke.last"
LOG_FILE="$STATE_DIR/latest-smoke.log"
RUNNER="$ROOT/.agents/scripts/verify-workflow-smoke.sh"
FAST_RUNNER="$ROOT/.agents/scripts/verify-workflow-smoke-fast.sh"
DIRTY_CHECKER="$ROOT/.agents/scripts/check-workflow-dirty.sh"
STALE_CHECKER="$ROOT/.agents/scripts/graphify-stale-check.sh"
PLANNING_HOOK="$ROOT/.agents/scripts/planning-hook.py"
SENSITIVE_GUARD="$ROOT/.agents/scripts/sensitive-command-guard.py"
EVENT="${1:-}"
STOP_SMOKE_MESSAGE=""

mkdir -p "$STATE_DIR"

# Codex hooks treat stdout as protocol output. Keep stdout empty unless we
# intentionally return valid hook JSON.
PAYLOAD_FILE=$(mktemp)
cat > "$PAYLOAD_FILE" || true
LOCK_ACQUIRED=0

cleanup() {
  rm -f "$PAYLOAD_FILE"
  if [ "$LOCK_ACQUIRED" -eq 1 ]; then
    rm -f "$LOCK_PID_FILE" "$LOCK_CREATED_FILE" 2>/dev/null || true
    rmdir "$LOCK_DIR" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

emit_hook_json() {
  guard_json=""
  planning_json=""

  if [ "$EVENT" = "pre-bash" ] && command -v python3 >/dev/null 2>&1 && [ -f "$SENSITIVE_GUARD" ]; then
    guard_json=$(python3 "$SENSITIVE_GUARD" "$ROOT" < "$PAYLOAD_FILE" 2>/dev/null || true)
  fi

  if command -v python3 >/dev/null 2>&1 && [ -f "$PLANNING_HOOK" ]; then
    planning_json=$(python3 "$PLANNING_HOOK" "$EVENT" "$ROOT" < "$PAYLOAD_FILE" 2>/dev/null || true)
  fi

  if [ -z "$guard_json$planning_json$STOP_SMOKE_MESSAGE" ]; then
    return 0
  fi

  if ! command -v python3 >/dev/null 2>&1; then
    if [ -n "$STOP_SMOKE_MESSAGE" ] && [ -z "$guard_json$planning_json" ]; then
      printf '{"systemMessage":"Stop workflow smoke failed; see .agent-state/flags/latest-smoke.log"}\n'
    fi
    return 0
  fi

  GUARD_JSON=$guard_json PLANNING_JSON=$planning_json STOP_SMOKE_MESSAGE=$STOP_SMOKE_MESSAGE python3 - <<'PY'
import json
import os
import sys

objects = []
for raw in (os.environ.get("GUARD_JSON", ""), os.environ.get("PLANNING_JSON", "")):
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            objects.append(obj)

blocks = [obj for obj in objects if obj.get("decision") == "block"]
messages = []
for obj in objects:
    msg = obj.get("systemMessage") or obj.get("reason")
    if msg:
        messages.append(str(msg))

stop_msg = os.environ.get("STOP_SMOKE_MESSAGE", "").strip()
if stop_msg:
    messages.append(stop_msg)

if not objects and not messages:
    sys.exit(0)

if blocks:
    out = dict(blocks[0])
    if messages:
        out["reason"] = "\n\n".join(messages)
else:
    out = {"systemMessage": "\n\n".join(messages)}

json.dump(out, sys.stdout, ensure_ascii=False)
sys.stdout.write("\n")
PY
}

lock_pid_alive() {
  pid=$1
  case "$pid" in
    ''|*[!0-9]*)
      return 1
      ;;
  esac
  kill -0 "$pid" 2>/dev/null
}

lock_is_stale() {
  now=$(date +%s 2>/dev/null || printf '0')
  if ! lock_epoch=$(workflow_file_mtime "$LOCK_DIR"); then
    return 1
  fi
  age=$((now - lock_epoch))
  [ "$age" -ge "$LOCK_STALE_SECONDS" ]
}

acquire_lock() {
  if mkdir "$LOCK_DIR" 2>/dev/null; then
    LOCK_ACQUIRED=1
    printf '%s\n' "$$" > "$LOCK_PID_FILE"
    workflow_utc_now > "$LOCK_CREATED_FILE" 2>/dev/null || true
    return 0
  fi

  existing_pid=""
  if [ -f "$LOCK_PID_FILE" ]; then
    existing_pid=$(cat "$LOCK_PID_FILE" 2>/dev/null || true)
  fi

  if lock_pid_alive "$existing_pid"; then
    return 1
  fi

  if lock_is_stale; then
    rm -f "$LOCK_PID_FILE" "$LOCK_CREATED_FILE" 2>/dev/null || true
    rmdir "$LOCK_DIR" 2>/dev/null || true
    if mkdir "$LOCK_DIR" 2>/dev/null; then
      LOCK_ACQUIRED=1
      printf '%s\n' "$$" > "$LOCK_PID_FILE"
      workflow_utc_now > "$LOCK_CREATED_FILE" 2>/dev/null || true
      return 0
    fi
  fi

  return 1
}

if [ "$EVENT" = "pre-bash" ]; then
  emit_hook_json
  exit 0
fi

if ! acquire_lock; then
  exit 0
fi

case "$EVENT" in
  session-start|user-prompt|post-bash)
    emit_hook_json
    exit 0
    ;;
  stop)
    if [ -f "$STALE_CHECKER" ]; then
      sh "$STALE_CHECKER" --mark --quiet >/dev/null 2>&1 || true
    fi

    if [ -f "$DIRTY_FLAG" ] || sh "$DIRTY_CHECKER" --quiet >/dev/null 2>&1; then
      SMOKE_RUNNER="$RUNNER"
      if [ -x "$FAST_RUNNER" ]; then
        SMOKE_RUNNER="$FAST_RUNNER"
      fi
      if bash "$SMOKE_RUNNER" >"$LOG_FILE" 2>&1; then
        workflow_utc_now > "$LAST_FILE"
        rm -f "$DIRTY_FLAG" "$LEGACY_DIRTY_FLAG" 2>/dev/null || true
      else
        printf '%s stop smoke failed\n' "$(workflow_utc_now)" > "$DIRTY_FLAG"
        STOP_SMOKE_MESSAGE="Stop workflow smoke failed; see .agent-state/flags/latest-smoke.log"
      fi
    fi
    emit_hook_json
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
