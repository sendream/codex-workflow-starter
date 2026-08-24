#!/usr/bin/env bash
# Package one trial run's evidence for centralized review.
# Usage: collect.sh <work-dir> [--outbox DIR]
set -euo pipefail

WORK="${1:?usage: collect.sh <work-dir> [--outbox DIR]}"
shift
OUTBOX="$(dirname "$WORK")/../outbox"
while [ $# -gt 0 ]; do
  case "$1" in
    --outbox) OUTBOX="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

WORK="$(cd "$WORK" && pwd)"
NAME="$(basename "$(dirname "$WORK")")-$(basename "$WORK")"
mkdir -p "$OUTBOX"
OUTBOX="$(cd "$OUTBOX" && pwd)"

cd "$WORK"
if [ -n "$(git status --porcelain)" ]; then
  echo "note: uncommitted changes present; committing as collection snapshot"
  git add -A
  git commit --quiet -m "trial: collection snapshot (uncommitted work)"
fi

git bundle create "$OUTBOX/$NAME.bundle" main
tar -czf "$OUTBOX/$NAME-untracked.tar.gz" \
  --exclude='.venv' \
  $(git ls-files --others --exclude-standard --directory 2>/dev/null) \
  $( [ -d .agent-state ] && echo .agent-state ) \
  trial/ 2>/dev/null || true

{
  echo "run: $NAME"
  echo "head: $(git rev-parse HEAD)"
  echo "collected_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "commits:"
  git log --oneline main | sed 's/^/  /'
} > "$OUTBOX/$NAME.info"

echo "collected -> $OUTBOX/$NAME.{bundle,info} + untracked tar"
