#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FAILURES=0
SMOKE_TMP="$(mktemp -d)"
trap 'rm -rf "$SMOKE_TMP"' EXIT

pass() {
  printf 'pass: %s\n' "$1"
}

fail() {
  printf 'fail: %s\n' "$1" >&2
  FAILURES=$((FAILURES + 1))
}

require_file() {
  if [[ -f "$ROOT/$1" ]]; then
    pass "file exists: $1"
  else
    fail "missing file: $1"
  fi
}

require_contains() {
  local file="$1"
  local pattern="$2"
  local label="$3"

  if grep -Eq -- "$pattern" "$ROOT/$file"; then
    pass "$label"
  else
    fail "$label"
  fi
}

python_syntax_check() {
  python3 - "$@" <<'PY'
import ast
import pathlib
import sys

for filename in sys.argv[1:]:
    source = pathlib.Path(filename).read_text(encoding="utf-8")
    ast.parse(source, filename=filename)
PY
}

if [[ -x "$ROOT/.agents/scripts/verify-workflow-smoke.sh" ]]; then
  require_contains ".agents/scripts/verify-workflow-smoke.sh" 'base-authoritative-smoke-20260611' "base workflow smoke is current, not stale full-profile fork"
  if "$ROOT/.agents/scripts/verify-workflow-smoke.sh"; then
    pass "base workflow smoke passes before full-only checks"
  else
    fail "base workflow smoke passes before full-only checks"
  fi
else
  fail "base workflow smoke script missing or not executable"
fi

require_file ".agents/scripts/hook-dispatch.sh"
require_file ".agents/scripts/verify-hooks-runtime.sh"
require_file ".agents/scripts/check-workflow-dirty.sh"
require_file ".agents/scripts/planning-hook.py"
require_file ".agents/scripts/planning-session-catchup.py"
require_file ".agents/scripts/planning-status.sh"
require_file ".agents/scripts/planning-check-complete.sh"
require_file ".agents/templates/task_archive.md"
require_file ".codex/hooks.json"

if bash -n "$ROOT/.agents/scripts/hook-dispatch.sh"; then
  pass "hook-dispatch.sh syntax"
else
  fail "hook-dispatch.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/verify-hooks-runtime.sh"; then
  pass "verify-hooks-runtime.sh syntax"
else
  fail "verify-hooks-runtime.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/check-workflow-dirty.sh"; then
  pass "check-workflow-dirty.sh syntax"
else
  fail "check-workflow-dirty.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/planning-status.sh"; then
  pass "planning-status.sh syntax"
else
  fail "planning-status.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/planning-check-complete.sh"; then
  pass "planning-check-complete.sh syntax"
else
  fail "planning-check-complete.sh syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/planning-hook.py" "$ROOT/.agents/scripts/planning-session-catchup.py"; then
  pass "planning hook python syntax"
else
  fail "planning hook python syntax"
fi

if (
  mkdir -p "$SMOKE_TMP/template-inactive"
  cat > "$SMOKE_TMP/template-inactive/task_plan.md" <<'EOF'
# Task Plan

## Task
一句话说明这次任务要解决什么问题。

## Current phase
- 阶段：理解中 / 规划中 / 执行中 / 验证中 / 收口中 / 已完成

## Traceability
- Active task id：optional / 待填写
EOF
  printf '# Progress\n\n## Review / Audit Boundary\n| item | value |\n|---|---|\n| Mode | review-only |\n' > "$SMOKE_TMP/template-inactive/progress.md"
  printf '# Findings\n' > "$SMOKE_TMP/template-inactive/findings.md"
	  status_output="$(python3 "$ROOT/.agents/scripts/planning-hook.py" status "$SMOKE_TMP/template-inactive")"
	  complete_output="$(python3 "$ROOT/.agents/scripts/planning-hook.py" check-complete "$SMOKE_TMP/template-inactive")"
	  post_bash_output="$(python3 "$ROOT/.agents/scripts/planning-hook.py" post-bash "$SMOKE_TMP/template-inactive")"
	  test -z "$post_bash_output" &&
	    printf '%s\n%s\n' "$status_output" "$complete_output" | grep -Eq 'No active task_plan\.md|template placeholder is inactive|review-only / plan-only'
	); then
  pass "planning hook treats raw template/review-only records as inactive"
else
  fail "planning hook treats raw template/review-only records as inactive"
fi

if "$ROOT/.agents/scripts/verify-hooks-runtime.sh" --fail-on-broken "$ROOT"; then
  pass "hooks runtime config is not broken; degraded status may require project trust or Codex hooks feature flag"
else
  fail "hooks runtime config is not broken"
fi

if python3 - "$ROOT/.codex/hooks.json" <<'PY'
import json
import pathlib
import sys

payload = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
hooks = payload.get("hooks", {})

assert "SessionStart" in hooks
assert "UserPromptSubmit" in hooks
assert "PreToolUse" in hooks
assert "PostToolUse" in hooks
assert "Stop" in hooks

pretool = hooks["PreToolUse"]
assert any(row.get("matcher") == "Bash" for row in pretool)

print("hooks-json-ok")
PY
then
  pass "hooks JSON contains expected full profile hooks"
else
  fail "hooks JSON contains expected full profile hooks"
fi

if (
  touch "$SMOKE_TMP/workflow-smoke.last"
  mkdir -p "$SMOKE_TMP/project/.agents/scripts" "$SMOKE_TMP/project/.agent-state/flags"
  cp "$ROOT/.agents/scripts/check-workflow-dirty.sh" "$SMOKE_TMP/project/.agents/scripts/check-workflow-dirty.sh"
  date -Iseconds > "$SMOKE_TMP/project/.agent-state/flags/workflow-smoke.last"
  sleep 1
  touch "$SMOKE_TMP/project/.agents/scripts/check-workflow-dirty.sh"
  sh "$SMOKE_TMP/project/.agents/scripts/check-workflow-dirty.sh" --quiet >/dev/null
); then
  pass "workflow dirty checker detects workflow asset changes"
else
  fail "workflow dirty checker detects workflow asset changes"
fi

require_contains ".agents/templates/task_archive.md" 'archive-ready' "full profile preserves archive staging rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'review-only / plan-only override|Review-only / plan-only override' "full profile preserves review-only planning override"
require_contains ".agents/templates/task_plan.md" 'Tier：待填写' "full profile preserves template placeholder-safe risk tier"

if [[ "$FAILURES" -eq 0 ]]; then
  printf 'full workflow smoke passed\n'
else
  printf 'full workflow smoke failed: %s failure(s)\n' "$FAILURES" >&2
fi

exit "$FAILURES"
