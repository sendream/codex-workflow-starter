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

ps_escape() {
  printf "%s" "$1" | sed "s/'/''/g"
}

PS_CHROME_REMOTE_PORT="$(ps_escape "$PORT")"
PS_CHROME_PROFILE_PREFIX="$(ps_escape "$PROFILE_PREFIX")"

powershell.exe -NoProfile -Command '
  $remotePort = '"'"$PS_CHROME_REMOTE_PORT"'"'
  $profilePrefix = '"'"$PS_CHROME_PROFILE_PREFIX"'"'

  if ([string]::IsNullOrWhiteSpace($remotePort) -or [string]::IsNullOrWhiteSpace($profilePrefix)) {
    Write-Error "remote port and profile prefix are required"
    exit 2
  }

  $procs = Get-CimInstance Win32_Process | Where-Object {
    $cmd = [string]$_.CommandLine
    $_.Name -eq "chrome.exe" -and
    $cmd.Contains("--remote-debugging-port=$remotePort") -and
    $cmd.Contains($profilePrefix)
  }

  if (-not $procs) {
    Write-Output "No matching Chrome processes found."
    exit 0
  }

  $matched = @($procs)
  $matched | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Write-Output ("Stopped {0} Chrome process(es)." -f $matched.Count)
' | tr -d '\r'
