#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  windows-chrome-cdp-check.sh [--port <port>] [--quiet]

Options:
  --port <port>   CDP 端口。默认 9222。
  --quiet         只看退出码，不输出 JSON。
  -h, --help      显示帮助。
EOF
}

PORT="9222"
QUIET=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port)
      PORT="${2:-}"
      shift 2
      ;;
    --quiet)
      QUIET=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "windows-chrome-cdp-check: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

JSON="$(curl -fsS --max-time 2 "http://127.0.0.1:${PORT}/json/version")"

if [[ "$QUIET" -ne 1 ]]; then
  printf '%s\n' "$JSON"
fi
