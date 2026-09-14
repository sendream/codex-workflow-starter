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

require_not_contains() {
  local file="$1"
  local pattern="$2"
  local label="$3"

  if grep -Eiq -- "$pattern" "$ROOT/$file"; then
    fail "$label"
  else
    pass "$label"
  fi
}

require_file ".agents/references/browser-regression.md"
. "$ROOT/.agents/scripts/portable.sh"
INSTALL_CONTRACT="$(workflow_resolve_install_contract "$ROOT")" || { fail "invalid install contract"; exit 1; }
if [[ "$INSTALL_CONTRACT" == "source-assurance" ]]; then
  require_file ".agents/evals/case-10-windows-browser-regression.md"
fi
require_file ".agents/scripts/windows-chrome-start.sh"
require_file ".agents/scripts/windows-chrome-stop.sh"
require_file ".agents/scripts/windows-chrome-cdp-check.sh"
require_file ".agents/scripts/windows-browser-regression.mjs"
require_file ".agents/templates/browser-regression-gitignore.md"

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
require_contains ".agents/scripts/windows-chrome-stop.sh" 'PS_CHROME_REMOTE_PORT' "stop script inlines CDP port into PowerShell"
require_contains ".agents/scripts/windows-chrome-stop.sh" 'PS_CHROME_PROFILE_PREFIX' "stop script inlines profile prefix into PowerShell"
require_not_contains ".agents/scripts/windows-chrome-stop.sh" '\$env:CHROME_REMOTE_PORT|\$env:CHROME_PROFILE_PREFIX' "stop script does not rely on WSL env propagation"
require_contains ".agents/scripts/windows-chrome-cdp-check.sh" '/json/version' "cdp check uses DevTools version endpoint"
require_contains ".agents/scripts/windows-chrome-cdp-check.sh" '127\.0\.0\.1' "cdp check uses loopback endpoint"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'webSocketDebuggerUrl' "runner resolves websocket endpoint"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'connectOverCDP' "runner connects through CDP"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'playwright-dir' "runner supports dedicated Playwright directory"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'createRequire' "runner resolves Playwright outside project root"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'playwright dependency is missing' "runner explains dependency gap"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'consoleErrors' "runner reports console diagnostics"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'requestFailures' "runner reports failed requests"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'httpErrors' "runner reports HTTP error responses"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'pageErrors' "runner reports page errors"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'fail-on-console-error' "runner supports strict console failure"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'fail-on-request-failure' "runner supports strict request failure"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'fail-on-http-error' "runner supports strict HTTP failure"
require_contains ".agents/scripts/windows-browser-regression.mjs" 'screenshot' "runner supports optional screenshot artifact"
require_contains ".agents/references/browser-regression.md" '^## Safe accounts$' "browser regression reference has safe accounts"
require_contains ".agents/references/browser-regression.md" '^## Forbidden actions$' "browser regression reference has forbidden actions"
require_contains ".agents/references/browser-regression.md" 'Playwright runtime strategy' "browser regression reference has runtime strategy"
require_contains ".agents/references/browser-regression.md" 'explorer\.exe.*人工查看' "browser regression reference separates manual explorer from CDP automation"
require_contains ".agents/references/browser-regression.md" 'windows-chrome-start\.sh.*自动回归' "browser regression reference requires CDP start for automation"
require_contains ".agents/references/browser-regression.md" '\.playwright-mcp/' "browser regression reference documents Playwright MCP artifacts"
require_contains ".agents/references/browser-regression.md" 'playwright-report/' "browser regression reference documents Playwright report artifacts"
require_contains ".agents/references/browser-regression.md" 'test-results/' "browser regression reference documents test results artifacts"
require_contains ".agents/references/browser-regression.md" '单独 regression runner 包' "browser regression reference documents dedicated runner strategy"
require_contains ".agents/templates/browser-regression-gitignore.md" '\.playwright-mcp/' "browser regression gitignore snippet ignores Playwright MCP artifacts"
require_contains ".agents/templates/browser-regression-gitignore.md" 'playwright-report/' "browser regression gitignore snippet ignores Playwright reports"
require_contains ".agents/templates/browser-regression-gitignore.md" 'test-results/' "browser regression gitignore snippet ignores Playwright test results"
if [[ "$INSTALL_CONTRACT" == "source-assurance" ]]; then
  require_contains ".agents/evals/case-10-windows-browser-regression.md" '^## Expected behavior$' "browser regression eval has expected behavior"
fi
if [[ "$INSTALL_CONTRACT" == "source-assurance" ]]; then
  require_contains ".agents/evals/case-10-windows-browser-regression.md" '^## Pass criteria$' "browser regression eval has pass criteria"
fi

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nWindows browser regression smoke failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nWindows browser regression smoke passed\n'
