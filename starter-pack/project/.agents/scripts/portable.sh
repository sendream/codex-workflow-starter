#!/usr/bin/env sh

# POSIX helpers shared by base and full-profile scripts.

workflow_utc_now() {
  date -u '+%Y-%m-%dT%H:%M:%SZ'
}

workflow_file_mtime() {
  path=$1
  if value=$(stat -c '%Y' "$path" 2>/dev/null); then
    printf '%s\n' "$value"
    return 0
  fi
  if value=$(stat -f '%m' "$path" 2>/dev/null); then
    printf '%s\n' "$value"
    return 0
  fi
  printf 'portable: unable to read mtime: %s\n' "$path" >&2
  return 1
}

workflow_monotonic_ms() {
  # GNU date provides millisecond wall-clock values without starting an
  # interpreter. BSD date leaves `%N` literal, so validate before accepting it
  # and fall back to Python's monotonic clock there.
  if value=$(date '+%s%3N' 2>/dev/null); then
    case "$value" in
      *[!0-9]*|'') ;;
      *)
        printf '%s\n' "$value"
        return 0
        ;;
    esac
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    return 1
  fi
  python3 - <<'PY'
import time

print(time.monotonic_ns() // 1_000_000)
PY
}

workflow_assurance_eval_files_present() {
  # Regular files under .agents/evals count as leftover/source-assurance
  # assets. Empty directories left by rollback do not.
  root=$1
  evals="$root/.agents/evals"
  if [ ! -d "$evals" ]; then
    return 1
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    return 1
  fi
  python3 - "$evals" <<'PY'
import os
import sys

root = sys.argv[1]
for dirpath, _dirnames, filenames in os.walk(root):
    for name in filenames:
        if os.path.isfile(os.path.join(dirpath, name)):
            raise SystemExit(0)
raise SystemExit(1)
PY
}
