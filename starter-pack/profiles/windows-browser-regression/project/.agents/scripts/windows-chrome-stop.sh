#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  windows-chrome-stop.sh [--port <port>] [--profile-prefix <prefix>]

Options:
  --port <port>             CDP 端口。默认 9222。
  --profile-prefix <name>   仅停止匹配该 profile 前缀的 Chrome。默认 codex-chrome-regression。
  -h, --help                显示帮助。
EOF
}

PORT="9222"
PROFILE_PREFIX="${PROFILE_PREFIX:-codex-chrome-regression}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port)
      PORT="${2:-}"
      shift 2
      ;;
    --profile-prefix)
      PROFILE_PREFIX="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "windows-chrome-stop: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if ! command -v powershell.exe >/dev/null 2>&1; then
  echo "windows-chrome-stop: powershell.exe is required" >&2
  exit 127
fi

export CHROME_REMOTE_PORT="$PORT"
export CHROME_PROFILE_PREFIX="$PROFILE_PREFIX"

powershell.exe -NoProfile -Command '
  $procs = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq "chrome.exe" -and
    $_.CommandLine -like "*--remote-debugging-port=$env:CHROME_REMOTE_PORT*" -and
    $_.CommandLine -like "*$env:CHROME_PROFILE_PREFIX*"
  }

  if (-not $procs) {
    Write-Output "No matching Chrome processes found."
    exit 0
  }

  $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Write-Output ("Stopped {0} Chrome process(es)." -f $procs.Count)
' | tr -d '\r'
