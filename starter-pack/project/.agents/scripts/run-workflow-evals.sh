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

printf '\nWorkflow evals passed\n'
