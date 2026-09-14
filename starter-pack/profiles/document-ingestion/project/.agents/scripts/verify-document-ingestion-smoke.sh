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

require_file ".agents/references/document-ingestion.md"
require_file ".agents/scripts/markitdown-convert.sh"
. "$ROOT/.agents/scripts/portable.sh"
INSTALL_CONTRACT="$(workflow_resolve_install_contract "$ROOT")" || { fail "invalid install contract"; exit 1; }
if [[ "$INSTALL_CONTRACT" == "source-assurance" ]]; then
  require_file ".agents/evals/case-23-document-ingestion.md"
fi

if bash -n "$ROOT/.agents/scripts/markitdown-convert.sh"; then
  pass "markitdown-convert.sh syntax"
else
  fail "markitdown-convert.sh syntax"
fi

require_contains ".agents/references/document-ingestion.md" '不默认启用 MarkItDown MCP' "document ingestion keeps MCP disabled by default"
require_contains ".agents/references/document-ingestion.md" '转换结果是外部资料 artifact' "document ingestion treats output as artifact"
require_contains ".agents/references/document-ingestion.md" '默认拒绝带 URI scheme' "document ingestion documents URI rejection"
if [[ "$INSTALL_CONTRACT" == "source-assurance" ]]; then
  require_contains ".agents/evals/case-23-document-ingestion.md" 'document-ingestion' "document ingestion eval exists"
  require_contains ".agents/evals/case-23-document-ingestion.md" '不启用 MarkItDown MCP' "document ingestion eval checks MCP boundary"
fi

tmp_input="$ROOT/.agent-state/runs/document-ingestion-smoke-input.txt"
mkdir -p "$(dirname "$tmp_input")"
printf 'hello markitdown smoke\n' > "$tmp_input"

if "$ROOT/.agents/scripts/markitdown-convert.sh" --input "$tmp_input" --run-id run_doc_smoke --dry-run >/tmp/markitdown-dry-run.out; then
  if grep -q 'command=markitdown' /tmp/markitdown-dry-run.out && grep -q 'run_doc_smoke' /tmp/markitdown-dry-run.out; then
    pass "markitdown wrapper dry-run works without installed dependency"
  else
    fail "markitdown wrapper dry-run works without installed dependency"
  fi
else
  fail "markitdown wrapper dry-run works without installed dependency"
fi

if "$ROOT/.agents/scripts/markitdown-convert.sh" --input 'https://example.com/doc.pdf' --dry-run >/tmp/markitdown-url.out 2>/tmp/markitdown-url.err; then
  fail "markitdown wrapper rejects URL input"
else
  if grep -q 'Refusing URI input' /tmp/markitdown-url.err; then
    pass "markitdown wrapper rejects URL input"
  else
    fail "markitdown wrapper rejects URL input"
  fi
fi

rm -f "$tmp_input"

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nDocument ingestion smoke failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nDocument ingestion smoke passed\n'
