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

if bash -n "$ROOT/.agents/scripts/markitdown-convert.sh"; then
  pass "markitdown-convert.sh syntax"
else
  fail "markitdown-convert.sh syntax"
fi

require_contains ".agents/references/document-ingestion.md" '不默认启用 MarkItDown MCP' "document ingestion keeps MCP disabled by default"
require_contains ".agents/references/document-ingestion.md" '转换结果是外部资料 artifact' "document ingestion treats output as artifact"
require_contains ".agents/references/document-ingestion.md" '默认拒绝带 URI scheme' "document ingestion documents URI rejection"
if [[ -f "$ROOT/.agents/evals/case-23-document-ingestion.md" ]]; then
  require_contains ".agents/evals/case-23-document-ingestion.md" 'document-ingestion' "document ingestion eval exists"
  require_contains ".agents/evals/case-23-document-ingestion.md" '不启用 MarkItDown MCP' "document ingestion eval checks MCP boundary"
fi

tmp_input="$ROOT/.agent-state/runs/document-ingestion-smoke-input.txt"
mkdir -p "$(dirname "$tmp_input")"
printf 'hello markitdown smoke\n' > "$tmp_input"
tmp_output="$(mktemp)"
tmp_error="$(mktemp)"
trap 'rm -f "$tmp_input" "$tmp_output" "$tmp_error"' EXIT

if "$ROOT/.agents/scripts/markitdown-convert.sh" --input "$tmp_input" --run-id run_doc_smoke --dry-run >"$tmp_output"; then
  if grep -q 'command=markitdown' "$tmp_output" && grep -q 'run_doc_smoke' "$tmp_output"; then
    pass "markitdown wrapper dry-run works without installed dependency"
  else
    fail "markitdown wrapper dry-run works without installed dependency"
  fi
else
  fail "markitdown wrapper dry-run works without installed dependency"
fi

if "$ROOT/.agents/scripts/markitdown-convert.sh" --input 'https://example.com/doc.pdf' --dry-run >"$tmp_output" 2>"$tmp_error"; then
  fail "markitdown wrapper rejects URL input"
else
  if grep -q 'Refusing URI input' "$tmp_error"; then
    pass "markitdown wrapper rejects URL input"
  else
    fail "markitdown wrapper rejects URL input"
  fi
fi

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nDocument ingestion smoke failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nDocument ingestion smoke passed\n'
