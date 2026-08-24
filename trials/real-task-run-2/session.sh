#!/usr/bin/env bash
# Run one agent session with automatic wall-clock recording.
# Usage: session.sh <work-dir> -- <tool-command...>
#   session.sh ~/trials/run2/codex/T03-instrumented -- codex
#   session.sh ~/trials/run2/grok/T05-bare -- grok
set -euo pipefail

WORK="${1:?usage: session.sh <work-dir> -- <tool-command...>}"
shift
[ "${1:-}" = "--" ] && shift
[ $# -gt 0 ] || { echo "missing tool command after --" >&2; exit 2; }

WORK="$(cd "$WORK" && pwd)"
mkdir -p "$WORK/trial/report"

START_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
START_S="$(date +%s)"
echo "session start: $START_ISO — launching: $*"

cd "$WORK"
set +e
"$@"
TOOL_EXIT=$?
set -e

END_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
END_S="$(date +%s)"
DUR=$((END_S - START_S))

{
  echo "started_utc: $START_ISO"
  echo "ended_utc: $END_ISO"
  echo "duration_seconds: $DUR"
  echo "tool_command: $*"
  echo "tool_exit: $TOOL_EXIT"
} > "$WORK/trial/report/wallclock.txt"

printf 'session end: %s (duration %dm%02ds)\n' "$END_ISO" $((DUR / 60)) $((DUR % 60))
echo
echo "粘贴该会话的 token/费用输出（Codex: 退出前跑 /status；Grok Build: 会话底部用量），"
echo "多行可粘贴，结束按 Ctrl-D；没有可粘贴的直接按 Ctrl-D："
USAGE="$(cat || true)"
if [ -n "${USAGE// /}" ]; then
  printf '%s\n' "$USAGE" > "$WORK/trial/report/usage.txt"
  echo "usage recorded -> trial/report/usage.txt"
else
  echo "unavailable" > "$WORK/trial/report/usage.txt"
  echo "usage recorded as: unavailable"
fi
