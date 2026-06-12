#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPTS="$ROOT/starter-pack/project/.agents/scripts"
MODE_BASE=0
MODE_FULL=0
MODE_ROOT_STATE=0
KEEP_TMP=0

usage() {
  cat <<'EOF'
Usage:
  verify-workflow-self-check.sh [--all] [--base] [--full] [--root-state] [--keep-tmp]

Purpose:
  Run source-repository self checks without installing the project workflow
  overlay into this repository root.

Modes:
  --all         Run base, full, and root-state checks. Default when no mode is set.
  --base        Run starter contract, base smoke, base evals, and negative eval.
  --full        Apply the full profile to a temporary project and run its smoke.
  --root-state  Validate this source repo's root task_plan/progress/findings state.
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

if [[ "$MODE_BASE$MODE_FULL$MODE_ROOT_STATE" == "000" ]]; then
  MODE_BASE=1
  MODE_FULL=1
  MODE_ROOT_STATE=1
fi

TMPDIRS=()
cleanup() {
  if [[ "$KEEP_TMP" -eq 1 ]]; then
    if [[ "${#TMPDIRS[@]}" -gt 0 ]]; then
      printf 'kept temporary directories:\n'
      printf '  %s\n' "${TMPDIRS[@]}"
    fi
    return
  fi
  for dir in "${TMPDIRS[@]}"; do
    rm -rf "$dir"
  done
}
trap cleanup EXIT

new_tmp() {
  local dir
  dir="$(mktemp -d)"
  TMPDIRS+=("$dir")
  printf '%s\n' "$dir"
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
  run bash "$repo/.agents/scripts/verify-workflow-smoke.sh"
  run bash "$repo/.agents/scripts/verify-workflow-smoke-full.sh"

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

run_root_state_checks() {
  local active_task_id
  active_task_id="$(extract_active_task_id || true)"

  run python3 "$SCRIPTS/validate-active-task-migration.py" --root "$ROOT" --format json
  run python3 "$SCRIPTS/validate-traceability.py" --root "$ROOT" --strict-trigger --format json
  run python3 "$SCRIPTS/validate-evidence-waivers.py" \
    --root "$ROOT" \
    --task-plan "$ROOT/task_plan.md" \
    --progress "$ROOT/progress.md" \
    --strict-trigger \
    --require-existing-artifacts \
    --format json
  run python3 "$SCRIPTS/validate-reviewer-assessment.py" --root "$ROOT" --strict-trigger --format json
  run python3 "$SCRIPTS/validate-knowledge-promotion.py" \
    --root "$ROOT" \
    --task-plan "$ROOT/task_plan.md" \
    --progress "$ROOT/progress.md" \
    --strict-trigger \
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

  if [[ -d "$ROOT/.agents/tasks" ]]; then
    run python3 "$SCRIPTS/validate-task-archive-hygiene.py" \
      --root "$ROOT" \
      --all-archives \
      --legacy-warn \
      --format json
  fi

  run git -C "$ROOT" diff --check
  check_changed_text_whitespace
}

if [[ "$MODE_BASE" -eq 1 ]]; then
  step "starter contract"
  run bash "$ROOT/starter-pack/scripts/verify-starter-pack-contract.sh"

  step "base smoke"
  run bash "$ROOT/starter-pack/project/.agents/scripts/verify-workflow-smoke.sh"

  step "base evals"
  run sh "$ROOT/starter-pack/project/.agents/scripts/run-workflow-evals.sh"

  step "negative eval"
  run_negative_eval
fi

if [[ "$MODE_FULL" -eq 1 ]]; then
  step "full profile temporary apply smoke"
  run_full_profile_smoke
fi

if [[ "$MODE_ROOT_STATE" -eq 1 ]]; then
  step "source root task state"
  run_root_state_checks
fi

printf '\nWorkflow source self-check passed\n'
