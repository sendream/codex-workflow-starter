#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  apply-starter-pack.sh --project-dir <path> [--global-dir <path>] [--profile <name>]... [--dry-run] [--overwrite]

Options:
  --project-dir <path>   目标项目根目录。必填。
  --global-dir <path>    可选。目标 Codex Home 目录；仅用于复制 global/AGENTS.md。
  --profile <name>       可选。可重复传入多个 profile，按传入顺序叠加。默认只复制 base。
  --dry-run              只输出将要复制或跳过的文件，不实际写入。
  --overwrite            允许覆盖已存在文件。默认不覆盖。
  -h, --help             显示帮助。

Behavior:
  - 默认只复制 starter-pack/project/ 下的文件到目标项目根目录
  - 每个 --profile 会在 base 后按顺序叠加 starter-pack/profiles/<name>/project/
  - 如果提供 --global-dir，则把 starter-pack/global/ 下的文件复制到目标目录
  - 默认不覆盖已有文件
EOF
}

PROJECT_DIR=""
GLOBAL_DIR=""
PROFILE_ARGS=()
DRY_RUN=0
OVERWRITE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-dir)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --global-dir)
      GLOBAL_DIR="${2:-}"
      shift 2
      ;;
    --profile)
      PROFILE_ARGS+=("${2:-}")
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --overwrite)
      OVERWRITE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ -z "$PROJECT_DIR" ]]; then
  echo "--project-dir is required" >&2
  usage >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACK_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PROJECT_SRC="${PACK_DIR}/project"
GLOBAL_SRC="${PACK_DIR}/global"

COPIED=0
SKIPPED=0
CREATED_TMP="$(mktemp)"

cleanup() {
  rm -f "$CREATED_TMP"
}

trap cleanup EXIT INT TERM

copy_tree() {
  local src_root="$1"
  local dst_root="$2"
  local allow_created_overwrite="${3:-0}"
  local file rel dst

  while IFS= read -r -d '' file; do
    rel="${file#${src_root}/}"
    dst="${dst_root}/${rel}"

    if [[ -e "$dst" && "$OVERWRITE" -ne 1 ]]; then
      if [[ "$allow_created_overwrite" -eq 1 ]] && grep -Fxq "$dst" "$CREATED_TMP"; then
        :
      else
        printf 'skip   %s\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
      fi
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
      if [[ -e "$dst" && "$OVERWRITE" -ne 1 && "$allow_created_overwrite" -eq 1 ]]; then
        printf 'overlay %s\n' "$dst"
      else
        printf 'copy   %s\n' "$dst"
      fi
      COPIED=$((COPIED + 1))
      printf '%s\n' "$dst" >> "$CREATED_TMP"
      continue
    fi

    mkdir -p "$(dirname "$dst")"
    cp -p "$file" "$dst"
    printf 'copied %s\n' "$dst"
    COPIED=$((COPIED + 1))
    printf '%s\n' "$dst" >> "$CREATED_TMP"
  done < <(find "$src_root" -type f -print0 | sort -z)
}

PROFILE_NAMES=()

for profile in "${PROFILE_ARGS[@]}"; do
  if [[ -z "$profile" ]]; then
    echo "profile name cannot be empty" >&2
    usage >&2
    exit 1
  fi

  if [[ "$profile" = "base" ]]; then
    continue
  fi

  PROFILE_SRC="${PACK_DIR}/profiles/${profile}/project"
  if [[ ! -d "$PROFILE_SRC" ]]; then
    echo "profile not found: $profile" >&2
    usage >&2
    exit 1
  fi

  PROFILE_NAMES+=("$profile")
done

copy_tree "$PROJECT_SRC" "$PROJECT_DIR" 0

for profile in "${PROFILE_NAMES[@]}"; do
  PROFILE_SRC="${PACK_DIR}/profiles/${profile}/project"
  copy_tree "$PROFILE_SRC" "$PROJECT_DIR" 1
done

if [[ -n "$GLOBAL_DIR" ]]; then
  copy_tree "$GLOBAL_SRC" "$GLOBAL_DIR" 0
fi

if [[ "${#PROFILE_NAMES[@]}" -gt 0 ]]; then
  PROFILE_SUMMARY=$(IFS=,; printf '%s' "${PROFILE_NAMES[*]}")
else
  PROFILE_SUMMARY="base-only"
fi

printf '\nSummary: copied=%d skipped=%d dry_run=%d overwrite=%d profiles=%s\n' \
  "$COPIED" "$SKIPPED" "$DRY_RUN" "$OVERWRITE" "$PROFILE_SUMMARY"
