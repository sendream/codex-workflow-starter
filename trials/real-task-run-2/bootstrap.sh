#!/usr/bin/env bash
# Bootstrap one trial working directory for real-task-run-2.
# Usage: bootstrap.sh --tool <codex|cursor|grok> --task <T01..T10> --mode <instrumented|bare> [--dest-root DIR] [--skip-baseline]
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$KIT_DIR/../.." && pwd)"
MANIFEST="$KIT_DIR/tasks/manifest.json"
APPLY_SCRIPT="$REPO_ROOT/starter-pack/scripts/apply-starter-pack.sh"

TOOL="" TASK="" MODE="" DEST_ROOT="${HOME}/trials/run2" SKIP_BASELINE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --tool) TOOL="$2"; shift 2 ;;
    --task) TASK="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --dest-root) DEST_ROOT="$2"; shift 2 ;;
    --skip-baseline) SKIP_BASELINE=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

case "$TOOL" in codex|cursor|grok) ;; *) echo "--tool must be codex|cursor|grok" >&2; exit 2 ;; esac
case "$MODE" in instrumented|bare) ;; *) echo "--mode must be instrumented|bare" >&2; exit 2 ;; esac
[ -f "$MANIFEST" ] || { echo "manifest not found: $MANIFEST" >&2; exit 2; }
[ -f "$KIT_DIR/tasks/$TASK.md" ] || { echo "task card not found: $TASK" >&2; exit 2; }

# ── locate a Python >= 3.10 (trial projects require it); override with PYTHON=... ──
BOOTSTRAP_PY=""
for cand in ${PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3; do
  command -v "$cand" >/dev/null 2>&1 || continue
  if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    BOOTSTRAP_PY="$(command -v "$cand")"
    break
  fi
done
[ -n "$BOOTSTRAP_PY" ] || { echo "no Python >= 3.10 found; set PYTHON=/path/to/python" >&2; exit 2; }
echo "using python: $BOOTSTRAP_PY ($("$BOOTSTRAP_PY" --version 2>&1))"

# ── read manifest fields for this task ──
read_manifest() {
  "$BOOTSTRAP_PY" - "$MANIFEST" "$TASK" <<'PY'
import json, sys
manifest = json.load(open(sys.argv[1]))
task = manifest["tasks"][sys.argv[2]]
repo_id = task["repo"]
repo = manifest["repos"][repo_id]
print(repo_id)
print(repo["clone_url"])
print(task["base_sha"])
print(repo["install"])
print(" ".join(repo["extra_packages"]))
print(repo["baseline_cmd"])
print(task.get("repro_cmd", ""))
print(task.get("repro_expect", "red"))
print(";".join(task.get("fixtures", [])))
print(";".join(f'{t["src"]}:{t["dest"]}' for t in task.get("inject_tests", [])))
PY
}
{ read -r REPO_ID; read -r CLONE_URL; read -r BASE_SHA; read -r INSTALL_EXTRA;
  read -r EXTRA_PKGS; read -r BASELINE_CMD; read -r REPRO_CMD; read -r REPRO_EXPECT;
  read -r FIXTURES; read -r INJECTS; } < <(read_manifest)

WORK="$DEST_ROOT/$TOOL/$TASK-$MODE"
MIRROR="$DEST_ROOT/.mirrors/$REPO_ID.git"
[ -e "$WORK" ] && { echo "work dir already exists: $WORK" >&2; exit 2; }
mkdir -p "$DEST_ROOT/.mirrors" "$(dirname "$WORK")"

echo "── [1/6] mirror: $REPO_ID"
if [ ! -d "$MIRROR" ]; then
  git clone --quiet --mirror "$CLONE_URL" "$MIRROR"
fi

echo "── [2/6] truncated checkout @ ${BASE_SHA:0:12} (history hidden by design)"
git init --quiet "$WORK"
git -C "$WORK" fetch --quiet --depth 1 "$MIRROR" "$BASE_SHA"
git -C "$WORK" checkout --quiet -b main FETCH_HEAD
git -C "$WORK" config user.name "trial-agent"
git -C "$WORK" config user.email "trial-agent@local"

echo "── [3/6] venv + dependencies"
"$BOOTSTRAP_PY" -m venv "$WORK/.venv"
VPY="$WORK/.venv/bin/python"
"$VPY" -m pip install --quiet --upgrade pip
( cd "$WORK" && "$VPY" -m pip install --quiet -e "$INSTALL_EXTRA" )
# shellcheck disable=SC2086
"$VPY" -m pip install --quiet $EXTRA_PKGS

echo "── [4/6] task materials"
mkdir -p "$WORK/trial/fixtures" "$WORK/trial/report"
cp "$KIT_DIR/tasks/$TASK.md" "$WORK/trial/TASK.md"
if [ -n "$FIXTURES" ]; then
  IFS=';' read -ra FIX_ARR <<< "$FIXTURES"
  for f in "${FIX_ARR[@]}"; do cp "$KIT_DIR/tasks/fixtures/$f" "$WORK/trial/fixtures/$f"; done
fi

if [ "$MODE" = "instrumented" ]; then
  echo "── [5/6] workflow overlay (profile=full)"
  bash "$APPLY_SCRIPT" --project-dir "$WORK" --profile full > "$WORK/trial/overlay-apply.txt" 2>&1
  OVERLAY_STATE="applied ($(git -C "$REPO_ROOT" rev-parse --short HEAD))"
else
  echo "── [5/6] bare mode: no overlay"
  OVERLAY_STATE="bare"
fi

BASELINE_STATE="skipped"
if [ "$SKIP_BASELINE" -eq 0 ]; then
  echo "── [6/6] baseline suite (pre-injection, may take minutes)"
  BASELINE_RUN="${BASELINE_CMD//\{python\}/$VPY}"
  if ( cd "$WORK" && eval "$BASELINE_RUN" ) > "$WORK/trial/baseline.txt" 2>&1; then
    BASELINE_STATE="green"
    : > "$WORK/trial/baseline-failures.txt"
  else
    grep '^FAILED' "$WORK/trial/baseline.txt" | sort > "$WORK/trial/baseline-failures.txt" || true
    KNOWN_FAILS="$(wc -l < "$WORK/trial/baseline-failures.txt" | tr -d ' ')"
    if [ "$KNOWN_FAILS" -gt 0 ] && [ "$KNOWN_FAILS" -le 10 ]; then
      BASELINE_STATE="green-with-$KNOWN_FAILS-known-environment-failures (recorded in trial/baseline-failures.txt)"
    else
      BASELINE_STATE="RED — $KNOWN_FAILS failures; inspect trial/baseline.txt before starting"
    fi
  fi
else
  echo "── [6/6] baseline skipped by flag"
fi

# inject upstream acceptance tests AFTER baseline so baseline stays clean
if [ -n "$INJECTS" ]; then
  IFS=';' read -ra INJ_ARR <<< "$INJECTS"
  for pair in "${INJ_ARR[@]}"; do
    src="${pair%%:*}"; dest="${pair#*:}"
    mkdir -p "$WORK/$(dirname "$dest")"
    cp "$KIT_DIR/tasks/fixtures/$src" "$WORK/$dest"
  done
  git -C "$WORK" add -A
  git -C "$WORK" commit --quiet -m "trial: inject acceptance test for $TASK"
fi

REPRO_STATE="none"
if [ -n "$REPRO_CMD" ]; then
  REPRO_RUN="${REPRO_CMD//\{python\}/$VPY}"
  if ( cd "$WORK" && eval "$REPRO_RUN" ) > "$WORK/trial/repro.txt" 2>&1; then
    if [ "$REPRO_EXPECT" = "measure" ]; then
      REPRO_STATE="reference recorded (see trial/repro.txt)"
    else
      REPRO_STATE="UNEXPECTED-GREEN — the defect did not reproduce; stop and report"
    fi
  else
    if [ "$REPRO_EXPECT" = "measure" ]; then
      REPRO_STATE="PROBE-ERROR — measurement probe failed; stop and report"
    else
      REPRO_STATE="red (defect reproduced, see trial/repro.txt)"
    fi
  fi
fi

cat > "$WORK/trial/READY.md" <<EOF
# Trial workspace ready

- task: $TASK   tool: $TOOL   mode: $MODE
- repo: $REPO_ID @ $BASE_SHA
- overlay: $OVERLAY_STATE
- baseline (pre-injection): $BASELINE_STATE
- acceptance repro: $REPRO_STATE
- python: $("$VPY" --version 2>&1)

Start the agent session in this directory. The task brief is trial/TASK.md.
EOF

echo
echo "READY: $WORK"
sed -n '3,9p' "$WORK/trial/READY.md"
