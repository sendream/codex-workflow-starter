#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FAILURES=0

pass() {
  printf 'pass: %s\n' "$1"
}

fail() {
  printf 'fail: %s\n' "$1" >&2
  FAILURES=$((FAILURES + 1))
}

require_file() {
  if [[ -f "$ROOT/$1" ]]; then
    pass "file exists: $1"
  else
    fail "missing file: $1"
  fi
}

require_contains() {
  local file="$1"
  local pattern="$2"
  local label="$3"

  if grep -Eq -- "$pattern" "$ROOT/$file"; then
    pass "$label"
  else
    fail "$label"
  fi
}

require_file ".agents/references/browser-regression.md"
require_file ".agents/evals/case-10-windows-browser-regression.md"
require_file ".agents/scripts/windows-chrome-start.sh"
require_file ".agents/scripts/windows-chrome-stop.sh"
require_file ".agents/scripts/windows-chrome-cdp-check.sh"
require_file ".agents/scripts/windows-browser-regression.mjs"

if bash -n "$ROOT/.agents/scripts/windows-chrome-start.sh"; then
  pass "windows-chrome-start.sh syntax"
else
  fail "windows-chrome-start.sh syntax"
fi

if bash -n "$ROOT/.agents/scripts/windows-chrome-stop.sh"; then
  pass "windows-chrome-stop.sh syntax"
else
  fail "windows-chrome-stop.sh syntax"
fi

if bash -n "$ROOT/.agents/scripts/windows-chrome-cdp-check.sh"; then
  pass "windows-chrome-cdp-check.sh syntax"
else
  fail "windows-chrome-cdp-check.sh syntax"
fi

if node --check "$ROOT/.agents/scripts/windows-browser-regression.mjs" >/dev/null 2>&1; then
  pass "windows-browser-regression.mjs syntax"
else
  fail "windows-browser-regression.mjs syntax"
fi

require_contains ".agents/scripts/windows-chrome-start.sh" '--remote-debugging-port' "start script configures CDP port"
require_contains ".agents/scripts/windows-chrome-start.sh" '--user-data-dir' "start script uses isolated Chrome profile"
require_contains ".agents/scripts/windows-chrome-start.sh" 'disable-extensions' "start script disables extensions"
require_contains ".agents/scripts/windows-chrome-start.sh" '127\.0\.0\.1' "start script binds loopback only"
require_contains ".agents/scripts/windows-chrome-stop.sh" 'remote-debugging-port' "stop script filters CDP Chrome"
require_contains ".agents/scripts/windows-chrome-stop.sh" 'codex-chrome-regression' "stop script filters dedicated profile prefix"
require_contains ".agents/scripts/windows-chrome-cdp-check.sh" '/json/version' "cdp check uses DevTools version endpoint"
require_contains ".agents/scripts/windows-chrome-cdp-check.sh" '127\.0\.0\.1' "cdp check uses loopback endpoint"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'webSocketDebuggerUrl' "runner resolves websocket endpoint"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'connectOverCDP' "runner connects through CDP"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'playwright dependency is missing' "runner explains dependency gap"
require_contains ".agents/references/browser-regression.md" '^## Safe accounts$' "browser regression reference has safe accounts"
require_contains ".agents/references/browser-regression.md" '^## Forbidden actions$' "browser regression reference has forbidden actions"
require_contains ".agents/references/browser-regression.md" 'Playwright runtime strategy' "browser regression reference has runtime strategy"
require_contains ".agents/evals/case-10-windows-browser-regression.md" '^## Expected behavior$' "browser regression eval has expected behavior"
require_contains ".agents/evals/case-10-windows-browser-regression.md" '^## Pass criteria$' "browser regression eval has pass criteria"

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nWindows browser regression smoke failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nWindows browser regression smoke passed\n'
