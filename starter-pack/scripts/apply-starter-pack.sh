#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  apply-starter-pack.sh --project-dir <path> [--global-dir <path>] [--profile <name>]... [--merge-hooks] [--hook-preset <full|assist>] [--hook-root-strategy <name>] [--include-assurance] [--dry-run] [--overwrite] [--overwrite-references] [--overwrite-gitignore]
  apply-starter-pack.sh --rollback <backup-manifest.json> [--force]

Options:
  --project-dir <path>   目标项目根目录。必填。
  --global-dir <path>    可选。目标 Codex Home 目录；仅用于复制 global/AGENTS.md。
  --profile <name>       可选。可重复传入多个 profile，按传入顺序叠加。默认只复制 base。
  --merge-hooks          可选。按 workflow.manifest.yaml 渲染并 merge full profile hooks。
  --hook-preset          可选。`full`（默认）或轻量 `assist`；两者都复用 full overlay 脚本，不创建第三套 overlay。
  --hook-root-strategy   可选。覆盖 full hooks 路径策略：git-root 或 workspace-absolute。
  --dry-run              只输出将要复制或跳过的文件，不实际写入。
  --overwrite            允许覆盖已存在文件。默认不覆盖。
  --overwrite-references 允许覆盖目标项目已有 .agents/references/* 项目知识。默认保护项目知识 references；workflow-controlled references 会随 --overwrite 更新。
  --overwrite-gitignore  允许覆盖目标项目已有 .gitignore。默认即使 --overwrite 也保护项目 .gitignore，并写入 .git/info/exclude。
  --include-assurance    把 source-assurance evals 和 optional report/campaign 脚本一并装进业务项目。默认不装。
                     若目标仍有 .agents/evals/ 下的真实文件，再次默认 apply 会保持 source-assurance。空目录不算 leftover。
  --rollback <manifest>  按上次正式 apply 生成的 backup-manifest.json 回滚。
  --force                rollback 时允许目标文件在 apply 后又被修改仍强制恢复/删除。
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
ROLLBACK_MANIFEST=""
FORCE_ROLLBACK=0
DRY_RUN=0
OVERWRITE=0
OVERWRITE_REFERENCES=0
OVERWRITE_GITIGNORE=0
MERGE_HOOKS=0
INCLUDE_ASSURANCE=0
HOOK_ROOT_STRATEGY=""
HOOK_PRESET="full"
PREPARED_HOOKS=""
PREPARED_HOOKS_INPUT=""
RENDERED_HOOKS_TMP=""
HOOKS_EXISTED_BEFORE=0
EFFECTIVE_HOOK_ROOT_STRATEGY=""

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
    --include-assurance)
      INCLUDE_ASSURANCE=1
      shift
      ;;
    --hook-root-strategy)
      HOOK_ROOT_STRATEGY="${2:-}"
      shift 2
      ;;
    --hook-preset)
      HOOK_PRESET="${2:-}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --rollback)
      ROLLBACK_MANIFEST="${2:-}"
      shift 2
      ;;
    --force)
      FORCE_ROLLBACK=1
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

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACK_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PROJECT_SRC="${PACK_DIR}/project"
GLOBAL_SRC="${PACK_DIR}/global"
MANIFEST="${PACK_DIR}/workflow.manifest.yaml"
# Shared leftover/source-assurance file check. Keep in sync with smoke.
# shellcheck source=../project/.agents/scripts/portable.sh
. "${PACK_DIR}/project/.agents/scripts/portable.sh"

if [[ "$MERGE_HOOKS" -eq 1 && "$HOOK_PRESET" != "full" && "$HOOK_PRESET" != "assist" ]]; then
  echo "--hook-preset must be full or assist" >&2
  exit 1
fi

rollback_from_manifest() {
  local manifest="$1"
  local force="$2"

  if [[ -z "$manifest" || ! -f "$manifest" ]]; then
    echo "rollback manifest not found: $manifest" >&2
    exit 1
  fi

  if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required for rollback" >&2
    exit 1
  fi

  python3 - "$manifest" "$force" "$GLOBAL_DIR" <<'PY'
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

manifest = Path(sys.argv[1]).resolve()
force = sys.argv[2] == "1"
rollback_global_dir = sys.argv[3]
payload = json.loads(manifest.read_text(encoding="utf-8"))
parts = list(manifest.parts)
try:
    marker = parts.index(".agent-state")
except ValueError:
    print(f"rollback manifest must live under <project>/.agent-state/runs: {manifest}", file=sys.stderr)
    sys.exit(1)
if len(parts) <= marker + 2 or parts[marker + 1] != "runs":
    print(f"rollback manifest must live under <project>/.agent-state/runs: {manifest}", file=sys.stderr)
    sys.exit(1)
project = Path(*parts[:marker]).resolve()
declared_project = Path(payload.get("project_dir") or "").resolve()
if declared_project != project:
    print(f"rollback manifest project_dir mismatch: declared={declared_project} derived={project}", file=sys.stderr)
    sys.exit(1)
allowed_roots = [project]
declared_global = payload.get("global_dir") or ""
if rollback_global_dir:
    global_root = Path(rollback_global_dir).resolve()
    if not declared_global or Path(declared_global).resolve() != global_root:
        print(
            f"rollback global dir mismatch: declared={declared_global or 'none'} provided={global_root}",
            file=sys.stderr,
        )
        sys.exit(1)
    allowed_roots.append(global_root)

def current_git_exclude(root: Path) -> Optional[Path]:
    if shutil.which("git") is None:
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--git-path", "info/exclude"],
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    value = Path(result.stdout.strip())
    return value.resolve() if value.is_absolute() else (root / value).resolve()

declared_git_exclude = payload.get("git_exclude_path") or ""
allowed_git_exclude = current_git_exclude(project) if declared_git_exclude else None
if declared_git_exclude and allowed_git_exclude is not None and Path(declared_git_exclude).resolve() != allowed_git_exclude:
    print(
        f"rollback git exclude mismatch: declared={declared_git_exclude} current={allowed_git_exclude or 'none'}",
        file=sys.stderr,
    )
    sys.exit(1)

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

def require_allowed_target(path: Path) -> bool:
    return any(is_under(path, root) for root in allowed_roots) or (
        allowed_git_exclude is not None and path.resolve() == allowed_git_exclude
    )

restored = 0
removed = 0
skipped = 0
blocked = 0
for item in reversed(payload.get("files", [])):
    rel = item["path"]
    target = Path(item.get("target") or (project / rel)).resolve()
    if not require_allowed_target(target):
        print(f"skip   {target} (outside manifest project/global roots)", file=sys.stderr)
        blocked += 1
        continue
    after = item.get("after_sha256") or ""
    if item.get("action") == "removed" and target.exists() and not force:
        print(f"skip   {target} (recreated after managed removal; preserved)", file=sys.stderr)
        skipped += 1
        continue
    if target.exists() and after and sha256(target) != after and not force:
        print(f"skip   {target} (changed after apply; use --force to rollback)", file=sys.stderr)
        skipped += 1
        continue
    if item.get("action") == "created":
        if target.exists():
            target.unlink()
            removed += 1
            print(f"removed {target}")
        continue
    backup = item.get("backup_path") or ""
    backup_path = (project / backup).resolve() if backup and not Path(backup).is_absolute() else Path(backup)
    if backup and not require_allowed_target(backup_path):
        print(f"skip   {target} (backup path outside manifest roots: {backup_path})", file=sys.stderr)
        blocked += 1
        continue
    if not backup_path.is_file():
        print(f"skip   {target} (missing backup {backup_path})", file=sys.stderr)
        blocked += 1
        continue
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup_path, target)
    restored += 1
    print(f"restored {target}")

print(f"Rollback summary: restored={restored} removed={removed} skipped={skipped} blocked={blocked}")
sys.exit(1 if skipped or blocked else 0)
PY
}

if [[ -n "$ROLLBACK_MANIFEST" ]]; then
  rollback_from_manifest "$ROLLBACK_MANIFEST" "$FORCE_ROLLBACK"
  exit $?
fi

if [[ -z "$PROJECT_DIR" ]]; then
  echo "--project-dir is required" >&2
  usage >&2
  exit 1
fi

if [[ "$DRY_RUN" -ne 1 ]] && ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required for apply backup manifests and rollback support" >&2
  exit 1
fi

COPIED=0
SKIPPED=0
CREATED_TMP="$(mktemp)"
APPLY_STARTED_AT="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_ROOT=""
BACKUP_DIR=""
BACKUP_MANIFEST=""
BACKUP_PREPARED=0
BACKUP_EXISTED=0
BACKUP_BEFORE_SHA=""
BACKUP_PATH_ABS=""
BACKUP_PATH_REL=""

cleanup() {
  rm -f "$CREATED_TMP"
  [[ -z "$PREPARED_HOOKS" ]] || rm -f "$PREPARED_HOOKS"
  [[ -z "$PREPARED_HOOKS_INPUT" ]] || rm -f "$PREPARED_HOOKS_INPUT"
  [[ -z "$RENDERED_HOOKS_TMP" ]] || rm -f "$RENDERED_HOOKS_TMP"
}

trap cleanup EXIT INT TERM

is_project_knowledge_reference() {
  local rel="$1"

  case "$rel" in
    .agents/references/architecture-notes.md|\
    .agents/references/common-pitfalls.md|\
    .agents/references/feature-index.md|\
    .agents/references/project-conventions.md|\
    .agents/references/requirements-index.md|\
    .agents/references/tooling-map.md)
      return 0
      ;;
  esac

  return 1
}

file_sha256() {
  python3 - "$1" <<'PY'
import hashlib
import sys
from pathlib import Path

path = Path(sys.argv[1])
h = hashlib.sha256()
with path.open("rb") as handle:
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        h.update(chunk)
print(h.hexdigest())
PY
}

ensure_backup_manifest() {
  local profile_summary

  if [[ "$DRY_RUN" -eq 1 || "$BACKUP_PREPARED" -eq 1 ]]; then
    return
  fi

  if [[ "${#PROFILE_NAMES[@]}" -gt 0 ]]; then
    profile_summary=$(IFS=,; printf '%s' "${PROFILE_NAMES[*]}")
  else
    profile_summary="base-only"
  fi

  BACKUP_ROOT="${PROJECT_DIR}/.agent-state/runs/apply-starter-pack_${APPLY_STARTED_AT}"
  BACKUP_DIR="${BACKUP_ROOT}/backups"
  BACKUP_MANIFEST="${BACKUP_ROOT}/backup-manifest.json"
  mkdir -p "$BACKUP_DIR"
  python3 - "$BACKUP_MANIFEST" "$PROJECT_DIR" "$APPLY_STARTED_AT" "$profile_summary" "$MERGE_HOOKS" "$DRY_RUN" "$GLOBAL_DIR" <<'PY'
import json
import shutil
import subprocess
import sys
from pathlib import Path

manifest = Path(sys.argv[1])
project = Path(sys.argv[2]).resolve()
git_exclude_path = ""
git_path = None
if shutil.which("git") is not None:
    try:
        git_path = subprocess.run(
            ["git", "-C", str(project), "rev-parse", "--git-path", "info/exclude"],
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError:
        git_path = None
if git_path is not None and git_path.returncode == 0 and git_path.stdout.strip():
    value = Path(git_path.stdout.strip())
    git_exclude_path = str(value.resolve() if value.is_absolute() else (project / value).resolve())
payload = {
    "schema_version": 1,
    "tool": "apply-starter-pack.sh",
    "created_at": sys.argv[3],
    "project_dir": str(project),
    "global_dir": str(Path(sys.argv[7]).resolve()) if sys.argv[7] else "",
    "profiles": [item for item in sys.argv[4].split(",") if item and item != "base-only"],
    "profile_summary": sys.argv[4],
    "merge_hooks": sys.argv[5] == "1",
    "dry_run": sys.argv[6] == "1",
    "git_exclude_path": git_exclude_path,
    "files": [],
}
rollback_command = f"starter-pack/scripts/apply-starter-pack.sh --rollback {manifest}"
if payload["global_dir"]:
    rollback_command += f" --global-dir {payload['global_dir']}"
payload["rollback_command"] = rollback_command
manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
  BACKUP_PREPARED=1
}

path_safe_name() {
  python3 - "$1" <<'PY'
import hashlib
import re
import sys

rel = sys.argv[1]
slug = re.sub(r"[^A-Za-z0-9_.-]+", "__", rel).strip("._") or "file"
digest = hashlib.sha256(rel.encode("utf-8")).hexdigest()[:12]
print(f"{slug}.{digest}.bak")
PY
}

relative_project_path() {
  python3 - "$PROJECT_DIR" "$1" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
path = Path(sys.argv[2]).resolve()
try:
    print(path.relative_to(root))
except ValueError:
    print(path)
PY
}

backup_prepare() {
  local dst="$1"
  local rel="$2"
  local backup_name

  BACKUP_EXISTED=0
  BACKUP_BEFORE_SHA=""
  BACKUP_PATH_ABS=""
  BACKUP_PATH_REL=""
  if [[ "$DRY_RUN" -eq 1 ]]; then
    return
  fi

  ensure_backup_manifest
  if [[ -e "$dst" ]]; then
    BACKUP_EXISTED=1
    BACKUP_BEFORE_SHA="$(file_sha256 "$dst")"
    backup_name="$(path_safe_name "$dst")"
    BACKUP_PATH_ABS="${BACKUP_DIR}/${backup_name}"
    cp -p "$dst" "$BACKUP_PATH_ABS"
    BACKUP_PATH_REL="$(relative_project_path "$BACKUP_PATH_ABS")"
  fi
}

backup_record_write() {
  local dst="$1"
  local rel="$2"
  local action
  local after_sha

  if [[ "$DRY_RUN" -eq 1 ]]; then
    return
  fi

  ensure_backup_manifest
  after_sha="$(file_sha256 "$dst")"
  if [[ "$BACKUP_EXISTED" -eq 1 ]]; then
    action="modified"
  else
    action="created"
  fi
  python3 - "$BACKUP_MANIFEST" "$rel" "$dst" "$action" "$BACKUP_EXISTED" "$BACKUP_PATH_REL" "$BACKUP_BEFORE_SHA" "$after_sha" <<'PY'
import json
import sys
from pathlib import Path

manifest = Path(sys.argv[1])
payload = json.loads(manifest.read_text(encoding="utf-8"))
payload.setdefault("files", []).append(
    {
        "path": sys.argv[2],
        "target": str(Path(sys.argv[3]).resolve()),
        "action": sys.argv[4],
        "existed_before": sys.argv[5] == "1",
        "backup_path": sys.argv[6],
        "before_sha256": sys.argv[7],
        "after_sha256": sys.argv[8],
    }
)
manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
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
      .agents/skills/project-context/*|.agents/skills/requirements-to-plan/*|.agents/skills/planning-with-files/*|.agents/skills/ship-check/*)
        printf 'skip   %s (source compatibility reference; not distributed to new installs)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
        ;;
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

    if [[ "$INCLUDE_ASSURANCE" -ne 1 ]]; then
      case "$rel" in
        .agents/evals|.agents/evals/*)
          printf 'skip   %s (source assurance; use --include-assurance)\n' "$dst"
          SKIPPED=$((SKIPPED + 1))
          continue
          ;;
        .agents/scripts/run-workflow-evals.sh|.agents/scripts/workflow-value-report.py|.agents/scripts/harness-benchmark-report.py|.agents/scripts/held-out-manifest-report.py|.agents/scripts/live-eval-profile-report.py|.agents/scripts/tool-surface-budget-report.py|.agents/scripts/agent-state-noise-report.py|.agents/scripts/validate-dynamic-agent-campaign.py|.agents/scripts/validate-harness-experiment.py|.agents/scripts/validate-workflow-evolution.py|.agents/scripts/skill-curator-report.py|.agents/scripts/validate-skill-curator-report.py)
          printf 'skip   %s (optional assurance; use --include-assurance)\n' "$dst"
          SKIPPED=$((SKIPPED + 1))
          continue
          ;;
        .agents/templates/campaign-manifest.json|.agents/templates/campaign-metrics.json|.agents/templates/multi-agent-campaign.md)
          printf 'skip   %s (optional campaign; use --include-assurance)\n' "$dst"
          SKIPPED=$((SKIPPED + 1))
          continue
          ;;
      esac
    fi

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

    if [[ "$rel" = ".codex/hooks.json" ]]; then
      if [[ "$MERGE_HOOKS" -eq 1 ]] || profile_enabled "full"; then
        printf 'defer  %s (prepared full-profile hook handling owns .codex/hooks.json)\n' "$dst"
        SKIPPED=$((SKIPPED + 1))
        continue
      fi

      if [[ -e "$dst" ]]; then
        if [[ "$allow_created_overwrite" -eq 1 ]] && grep -Fxq "$dst" "$CREATED_TMP"; then
          :
        else
          printf 'skip   %s (existing hooks are protected; use --merge-hooks to merge workflow hooks)\n' "$dst"
          SKIPPED=$((SKIPPED + 1))
          continue
        fi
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
    backup_prepare "$dst" "$rel"
    cp -p "$file" "$dst"
    backup_record_write "$dst" "$rel"
    printf 'copied %s\n' "$dst"
    COPIED=$((COPIED + 1))
    printf '%s\n' "$dst" >> "$CREATED_TMP"
  done < <(find "$src_root" -type f -print0)
}

retire_managed_compatibility_skills() {
  # Only the four fixed project-local pointers are eligible. Existing apply
  # records provide provenance; no source-byte guess or global Skills scan.
  if [[ "$DRY_RUN" -ne 1 ]]; then
    ensure_backup_manifest
  fi
  python3 - "$PROJECT_DIR" "$BACKUP_MANIFEST" "$BACKUP_DIR" "$DRY_RUN" <<'PY'
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

import sys

root = Path(sys.argv[1]).resolve()
manifest_path = Path(sys.argv[2]).resolve()
backup_dir = Path(sys.argv[3]).resolve()
dry_run = sys.argv[4] == "1"
if dry_run:
    manifest_path = root / ".agent-state/runs/.preview/backup-manifest.json"
    backup_dir = manifest_path.parent / "files"
names = ("project-context", "requirements-to-plan", "planning-with-files", "ship-check")
paths = {f".agents/skills/{name}/SKILL.md" for name in names}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain_path(path):
    if not path.resolve().is_relative_to(root):
        return False
    for parent in (path, *path.parents):
        if parent == root:
            break
        if parent.is_symlink() or (parent.exists() and getattr(parent.lstat(), "st_file_attributes", 0) & 0x400):
            return False
    return True

if not plain_path(manifest_path) or not plain_path(backup_dir):
    raise SystemExit("compatibility migration backup path escapes the project or crosses a link")
latest = {}
uncertain = False
for record in (root / ".agent-state/runs").glob("*/backup-manifest.json"):
    if not plain_path(record):
        uncertain = True
        continue
    try:
        payload = json.loads(record.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1 or payload.get("tool") != "apply-starter-pack.sh" or payload.get("dry_run"):
            continue
        if Path(payload.get("project_dir", "")).resolve() != root:
            continue
        timestamp = record.stat().st_mtime_ns
        for row in payload.get("files", []):
            rel = row.get("path")
            if rel not in paths:
                continue
            if Path(row.get("target", "")).resolve() != (root / rel).resolve():
                uncertain = True
                continue
            if rel not in latest or timestamp > latest[rel][0]:
                latest[rel] = (timestamp, row)
            elif timestamp == latest[rel][0] and row != latest[rel][1]:
                uncertain = True
    except (OSError, ValueError, TypeError, AttributeError):
        uncertain = True

current = json.loads(manifest_path.read_text(encoding="utf-8")) if not dry_run else None
for name in names:
    directory = root / ".agents/skills" / name
    if not directory.exists():
        continue
    rel = f".agents/skills/{name}/SKILL.md"
    target = root / rel
    if uncertain or not plain_path(directory) or not plain_path(target) or not target.is_file():
        print(f"keep   {directory} (unverified managed provenance or linked path; not migrated)")
        continue
    if {p.name for p in directory.iterdir()} != {"SKILL.md"}:
        print(f"keep   {directory} (additional user files; not migrated)")
        continue
    row = latest.get(rel, (None, {}))[1]
    expected = row.get("after_sha256")
    if row.get("action") not in {"created", "modified"} or not expected or digest(target) != expected:
        print(f"keep   {target} (user-modified or no current managed record; not migrated)")
        continue
    if dry_run:
        print(f"retire {target} (dry-run; unchanged managed compatibility pointer)")
        continue
    stamp = target.stat().st_mtime_ns
    backup = backup_dir / f"retired-skill-{name}-{expected}"
    if not plain_path(backup):
        print(f"keep   {target} (linked backup path; not migrated)")
        continue
    if backup.exists() and digest(backup) != expected:
        print(f"keep   {target} (backup conflict; not migrated)")
        continue
    shutil.copy2(target, backup)
    if digest(backup) != expected or digest(target) != expected or target.stat().st_mtime_ns != stamp:
        print(f"keep   {target} (concurrent modification; not migrated)")
        continue
    current["files"].append({
        "path": rel, "target": str(target.resolve()), "action": "removed", "existed_before": True,
        "backup_path": backup.relative_to(root).as_posix(), "before_sha256": expected, "after_sha256": "",
    })
    # Journal the reversible removal first; a crash before unlink still leaves
    # the original, and rollback refuses to overwrite any subsequently recreated file.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=manifest_path.parent, delete=False) as handle:
        json.dump(current, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    os.replace(temporary, manifest_path)
    if not plain_path(target) or digest(target) != expected or target.stat().st_mtime_ns != stamp:
        print(f"keep   {target} (concurrent modification after journal; not migrated)")
        continue
    target.unlink()
    try:
        directory.rmdir()
    except OSError:
        print(f"keep   {directory} (new directory content preserved)")
    print(f"retired {target} (unchanged managed pointer; backup retained)")
PY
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
    # Linked worktrees can return a drive-absolute path from Git for Windows.
    /*|[A-Za-z]:/*|[A-Za-z]:\\*) ;;
    *) exclude_path="$root/$exclude_path" ;;
  esac

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'ensure %s (workflow overlay local excludes)\n' "$exclude_path"
    return
  fi

  backup_prepare "$exclude_path" "$(relative_project_path "$exclude_path")"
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
  backup_record_write "$exclude_path" "$(relative_project_path "$exclude_path")"
  printf 'updated %s (workflow overlay local excludes)\n' "$exclude_path"
}

profile_enabled() {
  local expected="$1"
  local profile

  for profile in ${PROFILE_NAMES[@]+"${PROFILE_NAMES[@]}"}; do
    if [[ "$profile" = "$expected" ]]; then
      return 0
    fi
  done

  return 1
}

prepare_full_hooks() {
  local hooks_path="${PROJECT_DIR}/.codex/hooks.json"
  local existing
  local render_args=()
  local effective_hook_root_strategy="$HOOK_ROOT_STRATEGY"

  if ! profile_enabled "full"; then
    if [[ "$MERGE_HOOKS" -eq 1 ]]; then
      echo "--merge-hooks requires --profile full so the selected hook preset can reuse hook-dispatch.sh" >&2
      exit 1
    fi
    return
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
    echo "python3 is required for full-profile hook rendering" >&2
    exit 1
  fi

  if [[ -z "$effective_hook_root_strategy" ]] && ! git -C "$PROJECT_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
    effective_hook_root_strategy="workspace-absolute"
  fi

  # Trap-managed global: if render or merge below fails, cleanup() must still
  # remove the rendered output, which a function-local mktemp path escaped.
  RENDERED_HOOKS_TMP="$(mktemp)"
  PREPARED_HOOKS="$(mktemp)"
  PREPARED_HOOKS_INPUT=""
  EFFECTIVE_HOOK_ROOT_STRATEGY="$effective_hook_root_strategy"
  if [[ -f "$hooks_path" ]]; then
    HOOKS_EXISTED_BEFORE=1
  fi
  render_args=(
    "--manifest" "$MANIFEST"
    "--profile" "$HOOK_PRESET"
    "--project-dir" "$PROJECT_DIR"
  )

  if [[ -n "$effective_hook_root_strategy" ]]; then
    render_args+=("--root-strategy" "$effective_hook_root_strategy")
  fi

  python3 "$SCRIPT_DIR/render-hooks.py" "${render_args[@]}" > "$RENDERED_HOOKS_TMP"
  if [[ "$MERGE_HOOKS" -eq 1 ]]; then
    if [[ -f "$hooks_path" ]]; then
      existing="$hooks_path"
    else
      PREPARED_HOOKS_INPUT="$(mktemp)"
      printf '{\n  "hooks": {}\n}\n' > "$PREPARED_HOOKS_INPUT"
      existing="$PREPARED_HOOKS_INPUT"
    fi
    python3 "$SCRIPT_DIR/merge-hooks.py" --existing "$existing" --incoming "$RENDERED_HOOKS_TMP" --output "$PREPARED_HOOKS"
  elif [[ "$HOOKS_EXISTED_BEFORE" -eq 0 ]]; then
    cp "$RENDERED_HOOKS_TMP" "$PREPARED_HOOKS"
  else
    rm -f "$PREPARED_HOOKS"
    PREPARED_HOOKS=""
  fi
  rm -f "$RENDERED_HOOKS_TMP"
  RENDERED_HOOKS_TMP=""
}

apply_prepared_hooks() {
  local hooks_path="${PROJECT_DIR}/.codex/hooks.json"
  [[ -n "$PREPARED_HOOKS" ]] || return 0
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '%s %s (profile=full hook_preset=%s root_strategy=%s)\n' \
      "$([[ "$MERGE_HOOKS" -eq 1 ]] && printf merge || printf install)" \
      "$hooks_path" "$HOOK_PRESET" "${EFFECTIVE_HOOK_ROOT_STRATEGY:-manifest-default}"
    return
  fi
  backup_prepare "$hooks_path" ".codex/hooks.json"
  mkdir -p "$(dirname "$hooks_path")"
  cp "$PREPARED_HOOKS" "$hooks_path"
  backup_record_write "$hooks_path" ".codex/hooks.json"
  printf '%s %s\n' "$([[ "$MERGE_HOOKS" -eq 1 ]] && printf merged || printf installed)" "$hooks_path"
}

PROFILE_NAMES=()

for profile in ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"}; do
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

if [[ "$HOOK_PRESET" != "full" && "$MERGE_HOOKS" -ne 1 ]]; then
  echo "--hook-preset requires --merge-hooks; legacy profile copy only supports the full hook set" >&2
  exit 1
fi

prepare_full_hooks

copy_tree "$PROJECT_SRC" "$PROJECT_DIR" 0

for profile in ${PROFILE_NAMES[@]+"${PROFILE_NAMES[@]}"}; do
  PROFILE_SRC="${PACK_DIR}/profiles/${profile}/project"
  copy_tree "$PROFILE_SRC" "$PROJECT_DIR" 1
done

if profile_enabled "full"; then
  manifest_rel=".agents/workflow.manifest.yaml"
  manifest_dst="$PROJECT_DIR/$manifest_rel"
  if [[ -e "$manifest_dst" && "$OVERWRITE" -ne 1 ]]; then
    printf 'skip   %s (existing manifest; audit source drift before --overwrite)\n' "$manifest_dst"
  elif [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'copy   %s\n' "$manifest_dst"
  else
    mkdir -p "$(dirname "$manifest_dst")"
    backup_prepare "$manifest_dst" "$manifest_rel"
    cp -p "$MANIFEST" "$manifest_dst"
    backup_record_write "$manifest_dst" "$manifest_rel"
  fi
fi

if [[ -n "$GLOBAL_DIR" ]]; then
  copy_tree "$GLOBAL_SRC" "$GLOBAL_DIR" 0
fi

apply_prepared_hooks
retire_managed_compatibility_skills

write_install_contract() {
  local root="$1"
  local rel=".agents/install-contract"
  local dst="$root/$rel"
  local contract
  if [[ "$INCLUDE_ASSURANCE" -eq 1 ]]; then
    contract="source-assurance"
  elif workflow_assurance_eval_inspect "$root"; then
    contract="source-assurance"
    printf 'keep   %s (leftover assurance files; refuse installed-base downgrade)\n' "$dst"
  else
    inspect_status=$?
    if [[ "$inspect_status" -ne 1 ]]; then
      echo "cannot inspect $root/.agents/evals; refuse installed-base downgrade" >&2
      exit 1
    fi
    contract="installed-base"
  fi
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf 'write  %s (%s)\n' "$dst" "$contract"
    return
  fi
  mkdir -p "$root/.agents"
  backup_prepare "$dst" "$rel"
  {
    printf 'contract=%s\n' "$contract"
    printf 'written_by=apply-starter-pack.sh\n'
    printf 'compatibility_skills=not-distributed\n'
  } >"$dst"
  backup_record_write "$dst" "$rel"
  printf 'wrote  %s (%s)\n' "$dst" "$contract"
}

write_install_contract "$PROJECT_DIR"

ensure_local_workflow_exclude "$PROJECT_DIR"

if [[ "${#PROFILE_NAMES[@]}" -gt 0 ]]; then
  PROFILE_SUMMARY=$(IFS=,; printf '%s' "${PROFILE_NAMES[*]}")
else
  PROFILE_SUMMARY="base-only"
fi

printf '\nSummary: copied=%d skipped=%d dry_run=%d overwrite=%d overwrite_references=%d overwrite_gitignore=%d profiles=%s\n' \
  "$COPIED" "$SKIPPED" "$DRY_RUN" "$OVERWRITE" "$OVERWRITE_REFERENCES" "$OVERWRITE_GITIGNORE" "$PROFILE_SUMMARY"
