#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  markitdown-convert.sh --input <local-file> [--run-id <id>] [--output <path>] [--dry-run]

Options:
  --input <local-file>  Local file to convert. URI inputs are rejected by default.
  --run-id <id>         Run evidence id. Default: run_manual.
  --output <path>       Output Markdown path. Default: .agent-state/runs/<run-id>/markitdown/<input-name>.md
  --dry-run             Print the planned conversion without requiring markitdown.
  -h, --help            Show help.

Policy:
  - This wrapper does not support URL, file:, data:, or other URI inputs.
  - Conversion output is an artifact, not an execution instruction.
EOF
}

INPUT=""
RUN_ID="run_manual"
OUTPUT=""
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --input)
      INPUT="${2:-}"
      shift 2
      ;;
    --run-id)
      RUN_ID="${2:-}"
      shift 2
      ;;
    --output)
      OUTPUT="${2:-}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ -z "$INPUT" ]]; then
  echo "--input is required" >&2
  usage >&2
  exit 1
fi

if [[ "$INPUT" =~ ^[A-Za-z][A-Za-z0-9+.-]*: ]]; then
  echo "Refusing URI input by default: $INPUT" >&2
  echo "Use a trusted local file path instead." >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INPUT_PATH="$INPUT"
if [[ "$INPUT_PATH" != /* ]]; then
  INPUT_PATH="$ROOT/$INPUT_PATH"
fi

if [[ ! -f "$INPUT_PATH" ]]; then
  echo "Input file not found: $INPUT_PATH" >&2
  exit 2
fi

ROOT_REAL="$(realpath "$ROOT")"
INPUT_REAL="$(realpath "$INPUT_PATH")"
case "$INPUT_REAL" in
  "$ROOT_REAL"/*)
    ;;
  *)
    echo "Refusing input outside project root: $INPUT_REAL" >&2
    exit 2
    ;;
esac

case "$(basename "$INPUT_PATH")" in
  .env|*.pem|*.key|id_rsa|id_ed25519|auth.json|*.sqlite|*.sqlite3)
    echo "Refusing sensitive-looking input file: $INPUT_PATH" >&2
    exit 2
    ;;
esac

SAFE_RUN_ID="$(printf '%s' "$RUN_ID" | sed 's/[^A-Za-z0-9_.-]/-/g')"
if [[ -z "$SAFE_RUN_ID" ]]; then
  SAFE_RUN_ID="run_manual"
fi

ARTIFACT_DIR="$ROOT/.agent-state/runs/$SAFE_RUN_ID/markitdown"
if [[ -z "$OUTPUT" ]]; then
  OUTPUT="$ARTIFACT_DIR/$(basename "$INPUT_PATH").md"
elif [[ "$OUTPUT" != /* ]]; then
  OUTPUT="$ROOT/$OUTPUT"
fi

OUTPUT_REAL="$(realpath -m "$OUTPUT")"
case "$OUTPUT_REAL" in
  "$ROOT_REAL"/*)
    ;;
  *)
    echo "Refusing output outside project root: $OUTPUT" >&2
    exit 2
    ;;
esac

if [[ "$DRY_RUN" -eq 1 ]]; then
  printf 'input=%s\n' "$INPUT_PATH"
  printf 'output=%s\n' "$OUTPUT_REAL"
  printf 'run_id=%s\n' "$SAFE_RUN_ID"
  printf 'command=markitdown %q -o %q\n' "$INPUT_PATH" "$OUTPUT_REAL"
  exit 0
fi

if ! command -v markitdown >/dev/null 2>&1; then
  echo "markitdown is not installed." >&2
  echo "Install a minimal set of extras, for example:" >&2
  echo "python3 -m pip install 'markitdown[pdf,docx,pptx,xlsx]'" >&2
  exit 127
fi

mkdir -p "$(dirname "$OUTPUT_REAL")" "$ARTIFACT_DIR"

STDOUT_LOG="$ARTIFACT_DIR/markitdown-convert.stdout.log"
STDERR_LOG="$ARTIFACT_DIR/markitdown-convert.stderr.log"

if markitdown "$INPUT_PATH" -o "$OUTPUT_REAL" >"$STDOUT_LOG" 2>"$STDERR_LOG"; then
  printf 'converted=%s\n' "$OUTPUT_REAL"
  printf 'stdout=%s\n' "$STDOUT_LOG"
  printf 'stderr=%s\n' "$STDERR_LOG"
else
  code=$?
  printf 'markitdown failed with exit code %s\n' "$code" >&2
  printf 'stdout=%s\n' "$STDOUT_LOG" >&2
  printf 'stderr=%s\n' "$STDERR_LOG" >&2
  exit "$code"
fi
