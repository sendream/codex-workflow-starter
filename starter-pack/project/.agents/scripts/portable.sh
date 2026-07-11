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
