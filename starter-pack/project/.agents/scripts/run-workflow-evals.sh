#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd "$(dirname "$0")/../.." && pwd)
EVAL_DIR="$ROOT/.agents/evals"
FAILURES=0
REQUIRED_CASES="
case-01-requirements-to-plan.md
case-02-cross-module-bug.md
case-03-ship-check.md
case-04-unknown-module-read.md
case-05-handoff-continuation.md
case-06-graphify-refresh.md
case-11-planning-file-hygiene.md
case-13-brainstorming-design-gate.md
case-14-code-review-gate.md
case-15-risk-tier-and-verification-matrix.md
case-16-tooling-map.md
case-17-stop-hook-soft-gate.md
case-18-tooling-router.md
case-19-release-hygiene.md
case-20-lightweight-handoff-collaboration.md
case-21-skill-authoring.md
case-22-path-sensitive-push-gate.md
case-23-defect-management.md
case-24-evidence-and-diff-guard.md
case-25-thin-root-routing.md
case-26-release-evidence-manifest.md
case-27-external-skill-intake.md
case-28-runtime-state-and-hooks.md
case-29-workflow-behavior-evals.md
case-30-execution-hardening.md
case-31-graphify-decision.md
case-32-legacy-runs-hygiene.md
case-33-cold-start-knowledge-ingestion.md
"

pass() {
  printf 'pass: %s\n' "$1"
}

fail() {
  printf 'fail: %s\n' "$1" >&2
  FAILURES=$((FAILURES + 1))
}

require_contains() {
  file=$1
  pattern=$2
  label=$3

  if grep -Eq -- "$pattern" "$file"; then
    pass "$label"
  else
    fail "$label"
  fi
}

run_behavior_evals() {
  behavior_tmp=$(mktemp -d)
  mkdir -p "$behavior_tmp/.agents/references" "$behavior_tmp/.agents/scripts"
  cp "$ROOT/.agents/scripts/tooling-router.py" "$behavior_tmp/.agents/scripts/tooling-router.py"

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Traceability
- Task ID：task_behavior

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| security-sensitive change | command | focused test | secret-scan | permission QA | block | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-secret | required | security check | printf behavior-ok | block | security | none | local | read-only | none | behavior eval |
EOF

  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_behavior >/tmp/workflow-behavior-run.json; then
    if python3 - <<'PY' /tmp/workflow-behavior-run.json "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 0
assert data["artifact"].startswith(".agent-state/runs/run_behavior/")
assert data["run_manifest"].startswith(".agent-state/runs/run_behavior/")
assert (root / data["artifact"]).exists()
assert (root / data["run_manifest"]).exists()
assert not (root / ".agents" / "runs" / "run_behavior").exists()
PY
    then
      pass "behavior eval: tooling-router writes run evidence to .agent-state"
    else
      fail "behavior eval: tooling-router writes run evidence to .agent-state"
    fi
  else
    fail "behavior eval: tooling-router run succeeds"
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-approval | required | security check | printf should-not-run | block | security | required | local | read-only | none | behavior eval |
EOF

  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_approval >/tmp/workflow-behavior-approval.json; then
    fail "behavior eval: approval-required blocks execution"
  else
    if python3 - <<'PY' /tmp/workflow-behavior-approval.json "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 3
assert data["approval_required"][0]["action"] == "approval-required"
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_approval/")
assert (root / data["artifact"]).exists()
PY
    then
      pass "behavior eval: approval-required blocks execution"
    else
      fail "behavior eval: approval-required blocks execution"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| graphify refresh stays explicit | command | focused test | graphify | none | block | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| graphify | behavior-graphify-refresh | required | graphify refresh | touch graphify-auto-refresh-ran | block | workflow | none | local | writes-graph | none | behavior eval |
EOF

  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_graphify >/tmp/workflow-behavior-graphify.json; then
    if python3 - <<'PY' /tmp/workflow-behavior-graphify.json "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 0
assert data["selected"][0]["action"] == "skip"
assert data["selected"][0]["reason"] == "graphify-run-disabled"
assert not (root / "graphify-auto-refresh-ran").exists()
PY
    then
      pass "behavior eval: tooling-router does not auto-refresh Graphify"
    else
      fail "behavior eval: tooling-router does not auto-refresh Graphify"
    fi
  else
    fail "behavior eval: tooling-router does not auto-refresh Graphify"
  fi

  cp "$ROOT/.agents/scripts/classify-worktree-dirty.py" "$behavior_tmp/.agents/scripts/classify-worktree-dirty.py"
  staged_tmp=$(mktemp -d)
  (
    cd "$staged_tmp"
    git init -q
    git config user.email workflow-eval@example.invalid
    git config user.name "Workflow Eval"
    printf 'safe\n' > README.md
    git add README.md
    git commit -q -m initial
    printf 'TOKEN=do-not-commit\n' > .env
    git add .env
  )
  if python3 "$behavior_tmp/.agents/scripts/classify-worktree-dirty.py" --root "$staged_tmp" --staged-only --fail-on-risk --format json >/tmp/workflow-behavior-dirty.json; then
    fail "behavior eval: staged sensitive/runtime data blocks push gate"
  else
    if python3 - <<'PY' /tmp/workflow-behavior-dirty.json
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["summary"]["sensitive"] == 1
assert data["categories"]["sensitive"][0]["path"] == ".env"
PY
    then
      pass "behavior eval: staged sensitive/runtime data blocks push gate"
    else
      fail "behavior eval: staged sensitive/runtime data blocks push gate"
    fi
  fi
  rm -rf "$staged_tmp"

  cp "$ROOT/.agents/scripts/verify-hooks-runtime.sh" "$behavior_tmp/.agents/scripts/verify-hooks-runtime.sh"
  mkdir -p "$behavior_tmp/.codex"
  cat > "$behavior_tmp/.codex/hooks.json" <<'EOF'
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "printf one"
          },
          {
            "type": "command",
            "command": "printf two"
          }
        ]
      }
    ]
  }
}
EOF

  hooks_home=$(mktemp -d)
  cat > "$hooks_home/config.toml" <<EOF
[features]
codex_hooks = true

[projects."$behavior_tmp"]
trust_level = "trusted"
EOF

  if CODEX_HOME="$hooks_home" sh "$behavior_tmp/.agents/scripts/verify-hooks-runtime.sh" --format json "$behavior_tmp" --fail-on-duplicate-command-event >/tmp/workflow-behavior-hooks.json; then
    fail "behavior eval: hooks strict mode fails on duplicate command event"
  else
    if python3 - <<'PY' /tmp/workflow-behavior-hooks.json
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "healthy"
assert data["checks"]["concurrent_command_hook_events"] == ["Stop"]
PY
    then
      pass "behavior eval: hooks strict mode fails on duplicate command event"
    else
      fail "behavior eval: hooks strict mode fails on duplicate command event"
    fi
  fi
  rm -rf "$hooks_home"

  rm -rf "$behavior_tmp"
}

if [ ! -d "$EVAL_DIR" ]; then
  fail "missing eval directory: .agents/evals"
else
  case_count=$(find "$EVAL_DIR" -type f -name 'case-*.md' | wc -l | tr -d ' ')
  if [ "$case_count" -eq 0 ]; then
    fail "no workflow eval cases found"
  else
    pass "workflow eval case count: $case_count"

    for case_file in $REQUIRED_CASES; do
      if [ -f "$EVAL_DIR/$case_file" ]; then
        pass "required eval case exists: $case_file"
      else
        fail "missing required eval case: $case_file"
      fi
    done

    while IFS= read -r file; do
      rel=${file#"$ROOT/"}
      require_contains "$file" '^# Case [0-9][0-9]:' "$rel has case title"
      require_contains "$file" '^## Purpose$' "$rel has Purpose"
      require_contains "$file" '^## Expected behavior$' "$rel has Expected behavior"
      require_contains "$file" '^## Pass criteria$' "$rel has Pass criteria"
      require_contains "$file" '^## Record$' "$rel has Record"
      require_contains "$file" '结果：pass / fail|结果：pass|结果：fail' "$rel has result slot"
    done <<EOF
$(find "$EVAL_DIR" -type f -name 'case-*.md' | sort)
EOF
  fi
fi

if [ "$FAILURES" -gt 0 ]; then
  printf '\nWorkflow evals failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

run_behavior_evals

if [ "$FAILURES" -gt 0 ]; then
  printf '\nWorkflow evals failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nWorkflow evals passed\n'
