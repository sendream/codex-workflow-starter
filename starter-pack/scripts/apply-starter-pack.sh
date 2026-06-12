#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  apply-starter-pack.sh --project-dir <path> [--global-dir <path>] [--profile <name>]... [--merge-hooks] [--hook-root-strategy <name>] [--dry-run] [--overwrite] [--overwrite-references] [--overwrite-gitignore]

Options:
  --project-dir <path>   目标项目根目录。必填。
  --global-dir <path>    可选。目标 Codex Home 目录；仅用于复制 global/AGENTS.md。
  --profile <name>       可选。可重复传入多个 profile，按传入顺序叠加。默认只复制 base。
  --merge-hooks          可选。按 workflow.manifest.yaml 渲染并 merge full profile hooks。
  --hook-root-strategy   可选。覆盖 full hooks 路径策略：git-root 或 workspace-absolute。
  --dry-run              只输出将要复制或跳过的文件，不实际写入。
  --overwrite            允许覆盖已存在文件。默认不覆盖。
  --overwrite-references 允许覆盖目标项目已有 .agents/references/* 项目知识。默认保护项目知识 references；workflow-controlled references 会随 --overwrite 更新。
  --overwrite-gitignore  允许覆盖目标项目已有 .gitignore。默认即使 --overwrite 也保护项目 .gitignore，并写入 .git/info/exclude。
  -h, --help             显示帮助。

Behavior:
  - 默认只复制 starter-pack/project/ 下的文件到目标项目根目录
  - 每个 --profile 会在 base 后按顺序叠加 starter-pack/profiles/<name>/project/
  - 如果提供 --global-dir，则把 starter-pack/global/ 下的文件复制到目标目录
  - 默认不覆盖已有文件
  - 默认保护目标项目已有项目知识 references；更新 workflow 时允许 workflow-controlled references 随 --overwrite 同步，业务项目长期知识除非显式 --overwrite-references 不覆盖
  - 默认保护目标项目已有 .gitignore；workflow overlay 排除规则写入本地 .git/info/exclude，避免污染项目 ignore 规则
  - 默认不改写目标 .codex/hooks.json；只有显式 --merge-hooks 才做 hooks merge
EOF
}

PROJECT_DIR=""
GLOBAL_DIR=""
PROFILE_ARGS=()
DRY_RUN=0
OVERWRITE=0
OVERWRITE_REFERENCES=0
OVERWRITE_GITIGNORE=0
MERGE_HOOKS=0
HOOK_ROOT_STRATEGY=""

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
    --merge-hooks)
      MERGE_HOOKS=1
      shift
      ;;
    --hook-root-strategy)
      HOOK_ROOT_STRATEGY="${2:-}"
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
    --overwrite-references)
      OVERWRITE_REFERENCES=1
      shift
      ;;
    --overwrite-gitignore)
      OVERWRITE_GITIGNORE=1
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
MANIFEST="${PACK_DIR}/workflow.manifest.yaml"

COPIED=0
SKIPPED=0
CREATED_TMP="$(mktemp)"

cleanup() {
  rm -f "$CREATED_TMP"
}

trap cleanup EXIT INT TERM

is_project_knowledge_reference() {
  local rel="$1"

  case "$rel" in
    .agents/references/architecture-notes.md|\
    .agents/references/common-pitfalls.md|\
    .agents/references/feature-index.md|\
    .agents/references/project-conventions.md|\
    .agents/references/requirements-index.md)
      return 0
      ;;
  esac

  return 1
}

copy_tree() {
  local src_root="$1"
  local dst_root="$2"
  local allow_created_overwrite="${3:-0}"
  local file rel dst

  while IFS= read -r -d '' file; do
    rel="${file#${src_root}/}"
    dst="${dst_root}/${rel}"

    case "$rel" in
      __pycache__/*|*/__pycache__/*|*.pyc)
        printf 'skip   %s (generated python cache)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
        ;;
      graphify-out/*|*/graphify-out/*|.codegraph/*|*/.codegraph/*|codegraph-out/*|*/codegraph-out/*)
        printf 'skip   %s (generated structural index output)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
        ;;
    esac

    if [[ -e "$dst" && "$OVERWRITE_REFERENCES" -ne 1 && "$rel" == .agents/references/* ]] && is_project_knowledge_reference "$rel"; then
      if [[ "$allow_created_overwrite" -eq 1 ]] && grep -Fxq "$dst" "$CREATED_TMP"; then
        :
      else
        printf 'skip   %s (existing project knowledge reference; use --overwrite-references to replace)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
      fi
    fi

    if [[ "$rel" = ".gitignore" && -e "$dst" && "$OVERWRITE_GITIGNORE" -ne 1 ]]; then
      if [[ "$allow_created_overwrite" -eq 1 ]] && grep -Fxq "$dst" "$CREATED_TMP"; then
        :
      else
        printf 'skip   %s (existing project .gitignore; workflow excludes go to .git/info/exclude, use --overwrite-gitignore to replace)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
      fi
    fi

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

ensure_local_workflow_exclude() {
  local root="$1"
  local exclude_path
  local pattern
  local patterns=(
    "/AGENTS.md"
    "/GEMINI.md"
    "/code_review.md"
    "/task_plan.md"
    "/progress.md"
    "/findings.md"
    "/.agents/"
    "/.agent-state/"
    "/.rgignore"
    "/.geminiignore"
    "/.repomixignore"
    "/.aiderignore"
    "/.graphifyignore"
    "/graphify-out/"
    "**/graphify-out/"
    "/.codegraph/"
    "**/.codegraph/"
    "/codegraph-out/"
    "**/codegraph-out/"
    "/.codex/"
    "/docs/superpowers/"
  )

  if ! git -C "$root" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    return
  fi

  exclude_path="$(git -C "$root" rev-parse --git-path info/exclude)"
  case "$exclude_path" in
    /*) ;;
    *) exclude_path="$root/$exclude_path" ;;
  esac

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'ensure %s (workflow overlay local excludes)\n' "$exclude_path"
    return
  fi

  mkdir -p "$(dirname "$exclude_path")"
  touch "$exclude_path"
  if ! grep -Fq "# Codex workflow local overlay" "$exclude_path"; then
    {
      printf '\n# Codex workflow local overlay (managed by apply-starter-pack.sh)\n'
    } >> "$exclude_path"
  fi

  for pattern in "${patterns[@]}"; do
    if ! grep -Fxq "$pattern" "$exclude_path"; then
      printf '%s\n' "$pattern" >> "$exclude_path"
    fi
  done
  printf 'updated %s (workflow overlay local excludes)\n' "$exclude_path"
}

profile_enabled() {
  local expected="$1"
  local profile

  for profile in "${PROFILE_NAMES[@]}"; do
    if [[ "$profile" = "$expected" ]]; then
      return 0
    fi
  done

  return 1
}

merge_full_hooks() {
  local hooks_path="${PROJECT_DIR}/.codex/hooks.json"
  local rendered
  local merged
  local render_args=()

  if ! profile_enabled "full"; then
    echo "--merge-hooks requires --profile full so hook-dispatch.sh exists in the target project" >&2
    exit 1
  fi

  if [[ -n "$HOOK_ROOT_STRATEGY" && "$HOOK_ROOT_STRATEGY" != "git-root" && "$HOOK_ROOT_STRATEGY" != "workspace-absolute" ]]; then
    echo "--hook-root-strategy must be git-root or workspace-absolute" >&2
    exit 1
  fi

  if [[ ! -f "$MANIFEST" ]]; then
    echo "workflow manifest not found: $MANIFEST" >&2
    exit 1
  fi

  if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required for --merge-hooks" >&2
    exit 1
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    if [[ -n "$HOOK_ROOT_STRATEGY" ]]; then
      printf 'merge  %s (profile=full root_strategy=%s)\n' "$hooks_path" "$HOOK_ROOT_STRATEGY"
    else
      printf 'merge  %s (profile=full root_strategy=manifest-default)\n' "$hooks_path"
    fi
    return
  fi

  mkdir -p "$(dirname "$hooks_path")"
  if [[ ! -f "$hooks_path" ]]; then
    printf '{\n  "hooks": {}\n}\n' > "$hooks_path"
  fi

  rendered="$(mktemp)"
  merged="$(mktemp)"
  render_args=(
    "--manifest" "$MANIFEST"
    "--profile" "full"
    "--project-dir" "$PROJECT_DIR"
  )

  if [[ -n "$HOOK_ROOT_STRATEGY" ]]; then
    render_args+=("--root-strategy" "$HOOK_ROOT_STRATEGY")
  fi

  python3 "$SCRIPT_DIR/render-hooks.py" "${render_args[@]}" > "$rendered"
  python3 "$SCRIPT_DIR/merge-hooks.py" \
    --existing "$hooks_path" \
    --incoming "$rendered" \
    --output "$merged"
  cp "$merged" "$hooks_path"
  rm -f "$rendered" "$merged"
  printf 'merged %s\n' "$hooks_path"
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

if [[ "$MERGE_HOOKS" -eq 1 ]]; then
  merge_full_hooks
fi

ensure_local_workflow_exclude "$PROJECT_DIR"

if [[ "${#PROFILE_NAMES[@]}" -gt 0 ]]; then
  PROFILE_SUMMARY=$(IFS=,; printf '%s' "${PROFILE_NAMES[*]}")
else
  PROFILE_SUMMARY="base-only"
fi

printf '\nSummary: copied=%d skipped=%d dry_run=%d overwrite=%d overwrite_references=%d overwrite_gitignore=%d profiles=%s\n' \
  "$COPIED" "$SKIPPED" "$DRY_RUN" "$OVERWRITE" "$OVERWRITE_REFERENCES" "$OVERWRITE_GITIGNORE" "$PROFILE_SUMMARY"
