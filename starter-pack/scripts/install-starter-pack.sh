#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACK_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
APPLY_SCRIPT="${SCRIPT_DIR}/apply-starter-pack.sh"
PROVENANCE_SCRIPT="${SCRIPT_DIR}/install-provenance.py"
ORIGINAL_ARGS=("$@")

PROJECT_DIR=""
GLOBAL_DIR_CONFIGURED=0
PROFILE_ARGS=()
HOOK_PRESET="full"
HOOK_ROOT_STRATEGY=""
MERGE_HOOKS=0
INCLUDE_ASSURANCE_REQUESTED=0
DRY_RUN=0
ROLLBACK=0
HELP_ONLY=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-dir)
      [[ $# -ge 2 ]] || { echo "--project-dir requires a value" >&2; exit 2; }
      PROJECT_DIR="$2"
      shift 2
      ;;
    --global-dir)
      [[ $# -ge 2 ]] || { echo "--global-dir requires a value" >&2; exit 2; }
      GLOBAL_DIR_CONFIGURED=1
      shift 2
      ;;
    --profile)
      [[ $# -ge 2 ]] || { echo "--profile requires a value" >&2; exit 2; }
      PROFILE_ARGS+=("$2")
      shift 2
      ;;
    --hook-preset)
      [[ $# -ge 2 ]] || { echo "--hook-preset requires a value" >&2; exit 2; }
      HOOK_PRESET="$2"
      shift 2
      ;;
    --hook-root-strategy)
      [[ $# -ge 2 ]] || { echo "--hook-root-strategy requires a value" >&2; exit 2; }
      HOOK_ROOT_STRATEGY="$2"
      shift 2
      ;;
    --rollback)
      [[ $# -ge 2 ]] || { echo "--rollback requires a value" >&2; exit 2; }
      ROLLBACK=1
      shift 2
      ;;
    --merge-hooks)
      MERGE_HOOKS=1
      shift
      ;;
    --include-assurance)
      INCLUDE_ASSURANCE_REQUESTED=1
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      HELP_ONLY=1
      shift
      ;;
    *)
      # The delegated installer owns validation for every other argument.
      shift
      ;;
  esac
done

if [[ ! -x "$APPLY_SCRIPT" ]]; then
  echo "starter-pack apply engine is missing or not executable: $APPLY_SCRIPT" >&2
  exit 2
fi
if [[ ! -f "$PROVENANCE_SCRIPT" ]]; then
  echo "install provenance helper is missing: $PROVENANCE_SCRIPT" >&2
  exit 2
fi

BEFORE_MANIFESTS=""
AFTER_MANIFESTS=""
cleanup() {
  [[ -z "$BEFORE_MANIFESTS" ]] || rm -f "$BEFORE_MANIFESTS"
  [[ -z "$AFTER_MANIFESTS" ]] || rm -f "$AFTER_MANIFESTS"
}
trap cleanup EXIT INT TERM

list_backup_manifests() {
  local project="$1"
  local runs_root="$project/.agent-state/runs"
  if [[ ! -d "$runs_root" ]]; then
    return 0
  fi
  find "$runs_root" -type f -name backup-manifest.json -print 2>/dev/null | LC_ALL=C sort
}

avoid_backup_timestamp_collision() {
  local project="$1"
  local stamp
  local candidate
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  candidate="$project/.agent-state/runs/apply-starter-pack_${stamp}"
  while [[ -e "$candidate" ]]; do
    sleep 1
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    candidate="$project/.agent-state/runs/apply-starter-pack_${stamp}"
  done
}

if [[ "$DRY_RUN" -eq 0 && "$ROLLBACK" -eq 0 && "$HELP_ONLY" -eq 0 && -n "$PROJECT_DIR" ]]; then
  avoid_backup_timestamp_collision "$PROJECT_DIR"
  BEFORE_MANIFESTS="$(mktemp)"
  list_backup_manifests "$PROJECT_DIR" >"$BEFORE_MANIFESTS"
fi

"$APPLY_SCRIPT" "${ORIGINAL_ARGS[@]}"

if [[ "$DRY_RUN" -eq 1 || "$ROLLBACK" -eq 1 || "$HELP_ONLY" -eq 1 ]]; then
  exit 0
fi
if [[ -z "$PROJECT_DIR" ]]; then
  # Normally unreachable because the delegated installer rejects this first.
  echo "cannot write provenance without --project-dir" >&2
  exit 2
fi

AFTER_MANIFESTS="$(mktemp)"
list_backup_manifests "$PROJECT_DIR" >"$AFTER_MANIFESTS"
BACKUP_MANIFEST="$(comm -13 "$BEFORE_MANIFESTS" "$AFTER_MANIFESTS" | tail -n 1)"
if [[ -z "$BACKUP_MANIFEST" ]]; then
  echo "apply completed but no new backup manifest was found; refusing untracked provenance write" >&2
  exit 2
fi

FULL_PROFILE=0
for profile in ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"}; do
  if [[ "$profile" = "full" ]]; then
    FULL_PROFILE=1
    break
  fi
done

if [[ "$FULL_PROFILE" -eq 0 ]]; then
  EFFECTIVE_HOOK_ROOT_STRATEGY="not-applied"
elif [[ -n "$HOOK_ROOT_STRATEGY" ]]; then
  EFFECTIVE_HOOK_ROOT_STRATEGY="$HOOK_ROOT_STRATEGY"
elif git -C "$PROJECT_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
  EFFECTIVE_HOOK_ROOT_STRATEGY="git-root"
else
  EFFECTIVE_HOOK_ROOT_STRATEGY="workspace-absolute"
fi

PROVENANCE_ARGS=(
  write
  --pack-dir "$PACK_DIR"
  --project-dir "$PROJECT_DIR"
  --hook-preset "$HOOK_PRESET"
  --hook-root-strategy "$EFFECTIVE_HOOK_ROOT_STRATEGY"
  --backup-manifest "$BACKUP_MANIFEST"
)
for profile in ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"}; do
  PROVENANCE_ARGS+=(--profile "$profile")
done
if [[ "$MERGE_HOOKS" -eq 1 ]]; then
  PROVENANCE_ARGS+=(--merge-hooks)
fi
if [[ "$INCLUDE_ASSURANCE_REQUESTED" -eq 1 ]]; then
  PROVENANCE_ARGS+=(--include-assurance-requested)
fi
if [[ "$GLOBAL_DIR_CONFIGURED" -eq 1 ]]; then
  PROVENANCE_ARGS+=(--global-dir-configured)
fi

python3 "$PROVENANCE_SCRIPT" "${PROVENANCE_ARGS[@]}"
python3 "$PROVENANCE_SCRIPT" verify \
  --pack-dir "$PACK_DIR" \
  --project-dir "$PROJECT_DIR" \
  --format text
