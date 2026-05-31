#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
ROOT=$(CDPATH= cd "$SCRIPT_DIR/../.." && pwd)
STATE_DIR="$ROOT/.agent-state/flags"
LOCK_DIR="$STATE_DIR/workflow.lock"
DIRTY_FLAG="$STATE_DIR/workflow-dirty.flag"
LAST_FILE="$STATE_DIR/workflow-smoke.last"
LOG_FILE="$STATE_DIR/latest-smoke.log"
RUNNER="$ROOT/.agents/scripts/verify-workflow-smoke.sh"
DIRTY_CHECKER="$ROOT/.agents/scripts/check-workflow-dirty.sh"
STALE_CHECKER="$ROOT/.agents/scripts/graphify-stale-check.sh"
PLANNING_HOOK="$ROOT/.agents/scripts/planning-hook.py"
SENSITIVE_GUARD="$ROOT/.agents/scripts/sensitive-command-guard.py"
EVENT="${1:-}"

mkdir -p "$STATE_DIR"

# Codex hooks treat stdout as protocol output. Keep stdout empty unless we
# intentionally return valid hook JSON.
PAYLOAD_FILE=$(mktemp)
cat > "$PAYLOAD_FILE" || true
LOCK_ACQUIRED=0

cleanup() {
  rm -f "$PAYLOAD_FILE"
  if [ "$LOCK_ACQUIRED" -eq 1 ]; then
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

  if [ -z "$guard_json$planning_json" ]; then
    return 0
  fi

  GUARD_JSON=$guard_json PLANNING_JSON=$planning_json python3 - <<'PY'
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

if not objects:
    sys.exit(0)

blocks = [obj for obj in objects if obj.get("decision") == "block"]
messages = []
for obj in objects:
    msg = obj.get("systemMessage") or obj.get("reason")
    if msg:
        messages.append(str(msg))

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

if [ "$EVENT" = "pre-bash" ]; then
  emit_hook_json
  exit 0
fi

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  exit 0
fi
LOCK_ACQUIRED=1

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
      if bash "$RUNNER" >"$LOG_FILE" 2>&1; then
        date -Iseconds > "$LAST_FILE"
        rm -f "$DIRTY_FLAG"
      else
        printf '%s stop smoke failed\n' "$(date -Iseconds)" > "$DIRTY_FLAG"
      fi
    fi
    emit_hook_json
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
