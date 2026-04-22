#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  windows-chrome-start.sh [--url <target-url>] [--port <port>] [--chrome-path <path>] [--profile-prefix <prefix>]

Options:
  --url <target-url>        打开的初始地址。默认 about:blank。
  --port <port>             CDP 端口。默认 9222。
  --chrome-path <path>      Windows Chrome 在 WSL 中的路径。
  --profile-prefix <name>   独立 Chrome profile 目录前缀。默认 codex-chrome-regression。
  -h, --help                显示帮助。

Rules:
  - 只用于 WSL 中显式启动 Windows 宿主机 Chrome。
  - 必须使用独立 Chrome profile，不得复用个人日常 profile。
  - 如果 CDP 端口已被占用，脚本会拒绝继续。
EOF
}

TARGET_URL="about:blank"
PORT="9222"
WINDOWS_CHROME="${WINDOWS_CHROME:-/mnt/c/Program Files/Google/Chrome/Application/chrome.exe}"
PROFILE_PREFIX="${PROFILE_PREFIX:-codex-chrome-regression}"
REMOTE_ADDRESS="127.0.0.1"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --url)
      TARGET_URL="${2:-}"
      shift 2
      ;;
    --port)
      PORT="${2:-}"
      shift 2
      ;;
    --chrome-path)
      WINDOWS_CHROME="${2:-}"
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
      echo "windows-chrome-start: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "${WSL_INTEROP:-}" ]]; then
  echo "windows-chrome-start: this script expects WSL" >&2
  exit 2
fi

if ! command -v powershell.exe >/dev/null 2>&1; then
  echo "windows-chrome-start: powershell.exe is required" >&2
  exit 127
fi

if ! command -v wslpath >/dev/null 2>&1; then
  echo "windows-chrome-start: wslpath is required" >&2
  exit 127
fi

if [[ ! -f "$WINDOWS_CHROME" ]]; then
  echo "windows-chrome-start: Chrome not found at $WINDOWS_CHROME" >&2
  exit 2
fi

if curl -fsS --max-time 1 "http://127.0.0.1:${PORT}/json/version" >/dev/null 2>&1; then
  echo "windows-chrome-start: CDP port ${PORT} is already in use" >&2
  exit 2
fi

PROJECT_SLUG="$(basename "$PWD" | tr -cs '[:alnum:]' '-')"
PROJECT_SLUG="${PROJECT_SLUG#-}"
PROJECT_SLUG="${PROJECT_SLUG%-}"
if [[ -z "$PROJECT_SLUG" ]]; then
  PROJECT_SLUG="project"
fi

export CHROME_WIN_PATH="$(wslpath -w "$WINDOWS_CHROME")"
CHROME_TARGET_URL="$TARGET_URL"
CHROME_REMOTE_PORT="$PORT"
CHROME_REMOTE_ADDRESS="$REMOTE_ADDRESS"
CHROME_PROFILE_NAME="${PROFILE_PREFIX}-${PROJECT_SLUG}-${PORT}"

ps_escape() {
  printf "%s" "$1" | sed "s/'/''/g"
}

PS_CHROME_WIN_PATH="$(ps_escape "$CHROME_WIN_PATH")"
PS_CHROME_TARGET_URL="$(ps_escape "$CHROME_TARGET_URL")"
PS_CHROME_REMOTE_PORT="$(ps_escape "$CHROME_REMOTE_PORT")"
PS_CHROME_REMOTE_ADDRESS="$(ps_escape "$CHROME_REMOTE_ADDRESS")"
PS_CHROME_PROFILE_NAME="$(ps_escape "$CHROME_PROFILE_NAME")"

PROFILE_DIR="$(
  powershell.exe -NoProfile -Command '
    $chromePath = '"'"$PS_CHROME_WIN_PATH"'"'
    $targetUrl = '"'"$PS_CHROME_TARGET_URL"'"'
    $remotePort = '"'"$PS_CHROME_REMOTE_PORT"'"'
    $remoteAddress = '"'"$PS_CHROME_REMOTE_ADDRESS"'"'
    $profileName = '"'"$PS_CHROME_PROFILE_NAME"'"'
    $dir = Join-Path ([System.IO.Path]::GetTempPath()) $profileName
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Start-Process $chromePath -ArgumentList @(
      "--remote-debugging-port=$remotePort",
      "--remote-debugging-address=$remoteAddress",
      "--user-data-dir=$dir",
      "--no-first-run",
      "--disable-extensions",
      "--new-window",
      $targetUrl
    )
    Write-Output $dir
  ' | tr -d '\r'
)"

for _ in $(seq 1 20); do
  if curl -fsS --max-time 1 "http://127.0.0.1:${PORT}/json/version" >/dev/null 2>&1; then
    echo "Windows Chrome CDP ready on http://127.0.0.1:${PORT}"
    echo "Profile dir: ${PROFILE_DIR}"
    exit 0
  fi
  sleep 0.5
done

echo "windows-chrome-start: Chrome started but CDP port ${PORT} did not become ready in time" >&2
exit 1
