#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPTS="$ROOT/starter-pack/project/.agents/scripts"
MODE_BASE=0
MODE_FULL=0
MODE_ROOT_STATE=0
MODE_SOURCE_CLOSEOUT=0
KEEP_TMP=0

usage() {
  cat <<'EOF'
Usage:
  verify-workflow-self-check.sh [--all] [--base] [--full] [--root-state] [--source-closeout] [--keep-tmp]

Purpose:
  Run source-repository self checks without installing the project workflow
  overlay into this repository root.

Modes:
  --all         Run base, full, and root-state checks. Default when no mode is set.
  --base        Run starter contract, source-layout and installed-base smoke, base evals, and negative eval.
  --full        Apply the full profile to a temporary project and run its smoke.
  --root-state  Validate this source repo's root task_plan/progress/findings state.
  --source-closeout
                Validate source task state, optional knowledge-promotion ceremony, archive, and strict closeout explicitly.
                This is intentionally excluded from --all for pre-commit work.
  --keep-tmp    Keep temporary directories for debugging.

Boundaries:
  - Does not copy starter-pack/project into the source repository root.
  - Does not create root .agents/scripts, .agents/templates, or .agents/references.
  - Does not enable hooks in this repository.
  - Writes only temporary files unless --keep-tmp is used.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --all)
      MODE_BASE=1
      MODE_FULL=1
      MODE_ROOT_STATE=1
      ;;
    --base)
      MODE_BASE=1
      ;;
    --full)
      MODE_FULL=1
      ;;
    --root-state)
      MODE_ROOT_STATE=1
      ;;
    --source-closeout)
      MODE_SOURCE_CLOSEOUT=1
      ;;
    --keep-tmp)
      KEEP_TMP=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if [[ "$MODE_BASE$MODE_FULL$MODE_ROOT_STATE$MODE_SOURCE_CLOSEOUT" == "0000" ]]; then
  MODE_BASE=1
  MODE_FULL=1
  MODE_ROOT_STATE=1
fi

# All temporary directories live under one parent root created in the parent
# shell. new_tmp() is always called via command substitution, so registering
# paths in an array from inside it happens in a subshell and the parent never
# sees them: nothing was cleaned, --keep-tmp listed nothing, and on macOS
# Bash 3.2 the empty-array expansion in the EXIT trap turned a passing run
# into exit 1. A single root also keeps the trap free of array expansions.
TMP_ROOT="$(mktemp -d)"
cleanup() {
  rc=$?
  if [[ "$KEEP_TMP" -eq 1 ]]; then
    printf 'kept temporary root:\n  %s\n' "$TMP_ROOT"
    find "$TMP_ROOT" -mindepth 1 -maxdepth 1 2>/dev/null | sort | sed 's/^/  /' || true
  else
    rm -rf "$TMP_ROOT" || printf 'warning: failed to remove temporary root: %s\n' "$TMP_ROOT" >&2
  fi
  exit "$rc"
}
trap cleanup EXIT

new_tmp() {
  mktemp -d "$TMP_ROOT/self-check.XXXXXX"
}

step() {
  printf '\n== %s ==\n' "$1"
}

run() {
  printf '+'
  printf ' %q' "$@"
  printf '\n'
  "$@"
}

extract_active_task_id() {
  sed -n \
    -e 's/^- Active task id: `\([^`][^`]*\)`.*/\1/p' \
    -e 's/^- Active task id: \([^[:space:]]\+\).*/\1/p' \
    "$ROOT/task_plan.md" | head -n 1
}

check_changed_text_whitespace() {
  local file
  local failed=0
  while IFS= read -r file; do
    [[ -n "$file" && -f "$ROOT/$file" ]] || continue
    case "$file" in
      *.py|*.sh|*.md|*.json|*.yml|*.yaml|*.toml|*.txt)
        if grep -n '[[:blank:]]$' "$ROOT/$file"; then
          printf 'fail: trailing whitespace in changed text file: %s\n' "$file" >&2
          failed=1
        fi
        ;;
    esac
  done < <(git -C "$ROOT" ls-files -m -o --exclude-standard)
  if [[ "$failed" -ne 0 ]]; then
    exit 1
  fi
  printf 'pass: changed text files have no trailing whitespace\n'
}

run_negative_eval() {
  local tmp repo
  tmp="$(new_tmp)"
  repo="$tmp/repo"
  mkdir -p "$repo"
  cp -a "$ROOT/starter-pack/project/." "$repo/"
  rm -f "$repo/.agents/evals/case-11-planning-file-hygiene.md"
  if (cd "$repo" && sh ".agents/scripts/run-workflow-evals.sh"); then
    printf 'negative eval unexpectedly passed\n' >&2
    return 1
  fi
  printf 'pass: negative eval fails when a required case is missing\n'
}

run_installed_base_smoke() {
  local tmp repo
  tmp="$(new_tmp)"
  repo="$tmp/repo"
  mkdir -p "$repo"
  run "$ROOT/starter-pack/scripts/apply-starter-pack.sh" \
    --project-dir "$repo"
  # Default apply omits source-assurance evals. The installed smoke must use
  # the same contract: preflight + product-oracles, with assurance files skipped.
  run bash "$repo/.agents/scripts/verify-workflow-smoke.sh" --layer package-contract
}

run_full_profile_smoke() {
  local tmp repo stale_repo stale_output
  tmp="$(new_tmp)"
  repo="$tmp/repo"
  mkdir -p "$repo"
  run "$ROOT/starter-pack/scripts/apply-starter-pack.sh" \
    --project-dir "$repo" \
    --profile full \
    --merge-hooks
  run git -C "$repo" init
  if [[ "$MODE_BASE" -eq 1 ]]; then
    run env WORKFLOW_BASE_SMOKE_ALREADY_RUN=1 bash "$repo/.agents/scripts/verify-workflow-smoke-full.sh"
  else
    run bash "$repo/.agents/scripts/verify-workflow-smoke-full.sh"
  fi

  stale_repo="$tmp/stale-repo"
  stale_output="$tmp/stale-full-smoke.out"
  cp -a "$repo" "$stale_repo"
  cat > "$stale_repo/.agents/scripts/verify-workflow-smoke.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
# stale full-profile fork fixture: contains an old generic marker but not the base-authoritative marker.
echo "validate-run-manifest.py"
EOF
  chmod +x "$stale_repo/.agents/scripts/verify-workflow-smoke.sh"
  if bash "$stale_repo/.agents/scripts/verify-workflow-smoke-full.sh" >"$stale_output" 2>&1; then
    printf 'stale full-profile smoke fork unexpectedly passed\n' >&2
    cat "$stale_output" >&2
    return 1
  fi
  printf 'pass: full-only smoke rejects stale forked base smoke\n'
}

run_archive_checks() {
  local archive summary archive_name legacy_list
  local approved_legacy_digest="bb92f3332994728710b757aeed18ead54d6470d80e626e4c754b29291411b7f2"
  [[ -d "$ROOT/.agents/tasks" ]] || return 0
  legacy_list="$ROOT/.agents/tasks/legacy-schema-v0.txt"
  if [[ -f "$legacy_list" ]]; then
    run python3 - "$legacy_list" "$approved_legacy_digest" <<'PY'
import hashlib
import sys
from pathlib import Path

path = Path(sys.argv[1])
expected = sys.argv[2]
actual = hashlib.sha256(path.read_bytes()).hexdigest()
if actual != expected:
    raise SystemExit(
        f"legacy schema-v0 allowlist digest mismatch: expected {expected}, found {actual}"
    )
PY
  fi
  while IFS= read -r -d '' archive; do
    summary="$archive/summary.md"
    archive_name="$(basename "$archive")"
    if [[ -f "$summary" ]] && grep -Eq '^\|[[:space:]]*archive_schema_version[[:space:]]*\|[[:space:]]*1[[:space:]]*\|' "$summary"; then
      run python3 "$SCRIPTS/validate-task-archive-hygiene.py" \
        --root "$ROOT" \
        --archive "$archive" \
        --strict-new \
        --format json
    elif [[ -f "$legacy_list" ]] && grep -Fxq "$archive_name" "$legacy_list"; then
      run python3 "$SCRIPTS/validate-task-archive-hygiene.py" \
        --root "$ROOT" \
        --archive "$archive" \
        --legacy-warn \
        --format json
    else
      run python3 "$SCRIPTS/validate-task-archive-hygiene.py" \
        --root "$ROOT" \
        --archive "$archive" \
        --strict-new \
        --format json
    fi
  done < <(find "$ROOT/.agents/tasks" -mindepth 1 -maxdepth 1 -type d -print0)
}

run_source_closeout_check() {
  run python3 "$SCRIPTS/validate-active-task-migration.py" --root "$ROOT" --format json
  run python3 "$SCRIPTS/validate-knowledge-promotion.py" \
    --root "$ROOT" \
    --task-plan "$ROOT/task_plan.md" \
    --progress "$ROOT/progress.md" \
    --format json
  run_archive_checks
  run python3 "$SCRIPTS/validate-task-closeout.py" \
    --root "$ROOT" \
    --task-plan "$ROOT/task_plan.md" \
    --progress "$ROOT/progress.md" \
    --strict-trigger \
    --format json
}

run_root_state_checks() {
  local active_task_id
  active_task_id="$(extract_active_task_id || true)"

  run python3 "$SCRIPTS/validate-active-task-migration.py" \
    --root "$ROOT" \
    --require-existing-artifacts \
    --format json

  if [[ -n "$active_task_id" && -f "$ROOT/.agent-state/runs/$active_task_id/manifest.json" ]]; then
    run python3 "$SCRIPTS/validate-run-manifest.py" \
      --root "$ROOT" \
      --run "$active_task_id" \
      --strict-current \
      --require-existing-artifacts \
      --format json
  else
    printf 'skip: no current run manifest for active task id %s\n' "${active_task_id:-unknown}"
  fi

  run_archive_checks

  run git -C "$ROOT" diff --check
  check_changed_text_whitespace
}

if [[ "$MODE_BASE" -eq 1 ]]; then
  step "source Markdown links"
  run python3 "$ROOT/starter-pack/scripts/verify-source-markdown-links.py" --root "$ROOT"

  step "starter contract"
  run bash "$ROOT/starter-pack/scripts/verify-starter-pack-contract.sh"

  step "base smoke"
  run bash "$ROOT/starter-pack/project/.agents/scripts/verify-workflow-smoke.sh" --layer package-contract

  step "installed base smoke"
  run_installed_base_smoke

  step "base evals"
  run sh "$ROOT/starter-pack/project/.agents/scripts/run-workflow-evals.sh" --layer deterministic-behavior

  step "negative eval"
  run_negative_eval

  step "source installer and installed-profile audit regressions"
  run python3 "$ROOT/starter-pack/tests/test_workflow_audit_repairs.py"
fi

if [[ "$MODE_FULL" -eq 1 ]]; then
  step "full profile temporary apply smoke"
  run_full_profile_smoke
fi

if [[ "$MODE_ROOT_STATE" -eq 1 ]]; then
  step "source root task state"
  run_root_state_checks
fi

if [[ "$MODE_SOURCE_CLOSEOUT" -eq 1 ]]; then
  step "source closeout"
  run_source_closeout_check
fi

printf '\nWorkflow source self-check passed\n'
