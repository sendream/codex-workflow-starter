#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FAILURES=0

# All contract artifacts live in a private temp dir: fixed /tmp names are
# predictable (concurrent runs clobber each other) and follow pre-existing
# symlinks.
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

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

require_markdown_link() {
  local document="$1"
  local target="$2"
  local label="$3"
  local document_dir

  if ! grep -Fq -- "]($target)" "$ROOT/$document"; then
    fail "$label (link missing: $target)"
    return
  fi

  document_dir="$(cd "$(dirname "$ROOT/$document")" && pwd -P)"
  if [[ -f "$document_dir/$target" ]]; then
    pass "$label"
  else
    fail "$label (target missing: $target)"
  fi
}

require_text_order() {
  local file="$1"
  local first="$2"
  local second="$3"
  local third="$4"
  local label="$5"
  local first_line
  local second_line
  local third_line

  first_line="$(grep -n -m1 -F -- "$first" "$ROOT/$file" | cut -d: -f1 || true)"
  second_line="$(grep -n -m1 -F -- "$second" "$ROOT/$file" | cut -d: -f1 || true)"
  third_line="$(grep -n -m1 -F -- "$third" "$ROOT/$file" | cut -d: -f1 || true)"

  if [[ -n "$first_line" && -n "$second_line" && -n "$third_line" ]] \
    && ((first_line < second_line && second_line < third_line)); then
    pass "$label"
  else
    fail "$label"
  fi
}

source_budget_failure() {
  fail "$1; Relocate → Condense → Raise, and justify Raise in the commit or a source decision record"
}

require_source_template_budget() {
  local file="$1"
  local max_lines="$2"
  local max_bytes="$3"
  local line_label="$4"
  local byte_label="$5"
  local line_count
  local byte_count

  if [[ ! -f "$ROOT/$file" ]]; then
    fail "source template budget file missing: $file"
    return
  fi

  line_count="$(awk 'END { print NR }' "$ROOT/$file")"
  byte_count="$(wc -c <"$ROOT/$file" | tr -d '[:space:]')"
  if ((line_count <= max_lines)); then
    pass "$line_label: $line_count"
  else
    source_budget_failure "${line_label/stays within/exceeds}: $line_count"
  fi
  if ((byte_count <= max_bytes)); then
    pass "$byte_label: $byte_count bytes"
  else
    source_budget_failure "${byte_label/stays within/exceeds}: $byte_count bytes"
  fi
}

require_h2_list_budget() {
  local file="$1"
  local heading="$2"
  local max_items="$3"
  local label="$4"
  local item_count

  if [[ ! -f "$ROOT/$file" ]]; then
    fail "source template budget file missing: $file"
    return
  fi

  item_count="$(awk -v heading="$heading" '
    $0 == heading { active = 1; next }
    active && /^##[[:space:]]+/ { exit }
    active && /^-[[:space:]]+/ { count += 1 }
    END { print count + 0 }
  ' "$ROOT/$file")"
  if ((item_count <= max_items)); then
    pass "$label stays within ${max_items}-item budget: $item_count"
  else
    source_budget_failure "$label exceeds ${max_items}-item budget: $item_count"
  fi
}

require_file "starter-pack/workflow.manifest.yaml"
require_file "starter-pack/scripts/render-hooks.py"
require_file "starter-pack/scripts/merge-hooks.py"
require_file "starter-pack/scripts/workflow-sync-audit.py"
require_file "starter-pack/scripts/verify-workflow-self-check.sh"
require_file ".github/workflows/workflow-contract.yml"
require_file "starter-pack/project/.agent-state/README.md"
require_file "starter-pack/project/.agents/scripts/verify-hooks-runtime.sh"
require_file "starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py"
require_file "starter-pack/project/.agents/scripts/skill-curator-report.py"
require_file "starter-pack/project/.agents/scripts/runtime-skill-surface-report.py"
require_file "starter-pack/project/.agents/scripts/workflow-value-report.py"
require_file "starter-pack/project/.agents/scripts/agent-state-noise-report.py"
require_file "starter-pack/project/.agents/scripts/create-task-archive.py"
require_file "starter-pack/project/.agents/scripts/search-workflow-history.py"
require_file "starter-pack/project/.agents/evals/case-59-external-eval-advisory.md"
require_file "docs/parser-migration-follow-up.md"
require_file "starter-pack/profiles/document-ingestion/project/.agents/scripts/markitdown-convert.sh"
require_file "starter-pack/profiles/document-ingestion/project/.agents/scripts/verify-document-ingestion-smoke.sh"
require_file "starter-pack/profiles/document-ingestion/project/.agents/references/document-ingestion.md"

# These tight ceilings govern only the distributable source templates. The
# installed-project smoke retains its wider thin-root limits so projects can
# add local routing without turning source-template growth into a second budget.
require_source_template_budget \
  "starter-pack/project/AGENTS.md" \
  95 \
  9216 \
  "source project AGENTS stays within 95-line budget" \
  "source project AGENTS stays within 9 KiB budget"
require_source_template_budget \
  "starter-pack/global/AGENTS.md" \
  48 \
  4096 \
  "source global AGENTS stays within 48-line budget" \
  "source global AGENTS stays within 4 KiB budget"
require_h2_list_budget \
  "starter-pack/project/AGENTS.md" \
  "## 机械性子代理" \
  10 \
  "source mechanical subagent guidance"

require_contains "starter-pack/workflow.manifest.yaml" '"rootStrategy": "git-root"' "manifest records git-root strategy"
require_contains "starter-pack/workflow.manifest.yaml" '"workspace-absolute"' "manifest documents workspace-absolute strategy"
require_contains "starter-pack/scripts/apply-starter-pack.sh" '--merge-hooks' "apply supports explicit hook merge"
require_contains "starter-pack/scripts/apply-starter-pack.sh" '--hook-root-strategy' "apply supports hook root strategy override"
require_contains "starter-pack/scripts/apply-starter-pack.sh" '--overwrite-references' "apply exposes explicit project knowledge reference overwrite"
require_contains "starter-pack/scripts/apply-starter-pack.sh" '--overwrite-gitignore' "apply requires explicit gitignore overwrite"
require_contains "starter-pack/scripts/apply-starter-pack.sh" 'workflow overlay local excludes' "apply writes workflow excludes to local git exclude"
require_contains "starter-pack/profiles/full/project/.agents/evals/case-07-hooks-automation.md" 'canonical `PreToolUse apply_patch` guard' "full profile hooks case documents canonical apply_patch guard"
require_not_contains "starter-pack/profiles/full/project/.agents/evals/case-07-hooks-automation.md" '不包含 `PreToolUse`' "full profile hooks case does not contradict narrow PreToolUse guard"
require_contains "starter-pack/scripts/apply-starter-pack.sh" 'existing project knowledge reference' "apply explains protected knowledge reference skips"
require_contains "starter-pack/scripts/apply-starter-pack.sh" 'is_project_knowledge_reference' "apply distinguishes workflow references from project knowledge"
require_contains "starter-pack/scripts/apply-starter-pack.sh" 'existing project \.gitignore' "apply protects project gitignore by default"
require_contains "starter-pack/scripts/apply-starter-pack.sh" '__pycache__|\\.pyc' "apply skips Python cache artifacts"
require_contains "starter-pack/scripts/apply-starter-pack.sh" 'workspace-absolute' "apply can auto-select workspace-absolute hooks for non-git targets"
require_contains "starter-pack/README.md" 'workflow-sync-audit\.py' "README documents workflow sync audit"
require_not_contains "starter-pack/scripts/workflow-sync-audit.py" '\.write_text\(|\.mkdir\(|apply-starter-pack|merge-hooks|shell=True' "workflow sync audit has no writer/installer/shell runner calls"
require_contains "starter-pack/README.md" 'document-ingestion' "README documents document ingestion profile"
require_contains "starter-pack/README.md" 'validate-active-task-migration\.py' "README documents active task migration validator"
require_contains "starter-pack/README.md" 'python3[[:space:]]+\.agents/scripts/validate-workflow-overlay-boundary\.py' "README invokes non-executable workflow overlay validator through python3"
require_contains "starter-pack/README.md" '--rollback.*backup-manifest|backup-manifest.*--rollback' "README documents rollback usage"
require_contains "starter-pack/README.md" 'runtime-skill-surface-report\.py' "README documents runtime skill/plugin surface report"
require_text_order "starter-pack/README.md" '### 所有安装合同可用' 'runtime-skill-surface-report.py' '### source-assurance 才保证存在' "README classifies runtime skill/plugin surface report as installed-base"
require_contains "starter-pack/README.md" 'workflow-value-report\.py' "README documents workflow value report"
require_text_order "starter-pack/README.md" '### 所有安装合同可用' '### source-assurance 才保证存在' 'workflow-value-report.py' "README classifies workflow value report as source-assurance"
require_contains "starter-pack/README.md" 'agent-state-noise-report\.py' "README documents agent-state noise report"
require_text_order "starter-pack/README.md" '### 所有安装合同可用' '### source-assurance 才保证存在' 'agent-state-noise-report.py' "README classifies agent-state noise report as source-assurance"
require_not_contains "starter-pack/project/.agents/scripts/agent-state-noise-report.py" '\.write_text\(|\.mkdir\(|shutil\.rmtree|unlink\(|remove\(|shell=True' "agent-state noise report has no writer/deleter/shell runner calls"
require_contains "starter-pack/README.md" 'create-task-archive\.py' "README documents explicit task archive helper"
require_contains "starter-pack/README.md" '\.agent-state/' "README documents agent-state runtime directory"
require_contains "starter-pack/README.md" 'verify-hooks-runtime\.sh' "README documents hooks runtime self-check"
require_markdown_link "starter-pack/README.md" 'project/AGENTS.md' "README routes runtime rules to project AGENTS"
require_markdown_link "starter-pack/README.md" 'project/code_review.md' "README routes review execution to code_review"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/gate-cards.md' "README routes gate triggers to Gate Cards"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/routing-planning.md' "README routes planning policy to routing-planning"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/context-memory.md' "README routes context policy to context-memory"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/reviewer-governance.md' "README routes reviewer policy to reviewer-governance"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/verification-evidence.md' "README routes evidence policy to verification-evidence"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/lifecycle-recovery.md' "README routes lifecycle policy to lifecycle-recovery"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/tooling-safety.md' "README routes tooling policy to tooling-safety"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/workflow/evolution-experiments.md' "README routes evolution policy to evolution-experiments"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/tooling-map.md' "README routes tool inventory to tooling-map"
require_markdown_link "starter-pack/README.md" 'project/.agents/references/validator-map.md' "README routes validation profiles to validator-map"
require_markdown_link "starter-pack/README.md" 'project/.agents/templates/project-bootstrap-checklist.md' "README routes onboarding checklist to project-bootstrap-checklist"
require_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" 'source-assurance.*\.agents/evals.*installed-base.*不要求' "bootstrap checklist classifies eval fixtures as source-assurance only"
require_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" 'source-assurance.*run-workflow-evals.*installed-base.*不要求' "bootstrap checklist makes deterministic eval source-assurance only"
require_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" 'source-assurance.*固定 smoke cases.*fixtures.*存在.*installed-base.*不要求' "bootstrap checklist makes fixed smoke-case sampling source-assurance only"
require_not_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" '`requirements-to-plan`.*显式触发' "bootstrap checklist does not route planning through legacy wrapper"
require_not_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" '`ship-check`.*显式触发' "bootstrap checklist does not route ship checks through legacy wrapper"
require_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" 'G03.*Requirement Contract' "bootstrap checklist routes planning directly through G03"
require_contains "starter-pack/project/.agents/templates/project-bootstrap-checklist.md" 'G17.*delivery' "bootstrap checklist routes delivery decisions directly through G17"
require_contains "starter-pack/README.md" 'base / all-contract quick preflight' "README names fast smoke as base quick preflight"
require_text_order "starter-pack/README.md" '### 所有安装合同可用' 'base / all-contract quick preflight' '### source-assurance 才保证存在' "README classifies fast smoke as installed-base"
require_contains "codex_multi_project_final_total_v5.md" 'Canonical templates|canonical templates' "total document points to canonical templates"
require_contains "codex_multi_project_final_total_v5.md" '不再内嵌整份模板' "total document avoids embedded templates"
require_contains "codex_multi_project_final_total_v5.md" 'role-review-scenario-packet.md' "total document documents scenario packet snapshot"
require_not_contains "codex_multi_project_final_total_v5.md" '## Role split' "total document does not contain stale task_plan template"
require_not_contains "codex_multi_project_final_total_v5.md" 'target[[:space:]]*\|[[:space:]]*update needed' "total document does not contain stale knowledge promotion template"
require_contains "starter-pack/profiles/document-ingestion/project/.agents/scripts/markitdown-convert.sh" 'Refusing URI input' "MarkItDown wrapper rejects URI input"
require_contains "starter-pack/profiles/document-ingestion/project/.agents/references/document-ingestion.md" '不默认启用 MarkItDown MCP' "document ingestion reference keeps MCP disabled"
require_contains ".github/workflows/workflow-contract.yml" 'Document ingestion profile smoke' "CI runs document ingestion profile smoke"
require_contains ".github/workflows/workflow-contract.yml" 'macos-14' "CI includes macOS lightweight smoke"
require_contains ".github/workflows/workflow-contract.yml" 'WSL-compatible semantics; not WSL runtime verification' "CI narrows WSL coverage to compatible semantics rather than runtime verification"
require_not_contains ".github/workflows/workflow-contract.yml" 'windows-2022' "CI does not mislabel Windows Git Bash as WSL coverage"
require_contains ".github/workflows/workflow-contract.yml" 'Cross-platform lightweight smoke|lightweight smoke' "CI labels cross-platform lightweight smoke"
require_contains "docs/parser-migration-follow-up.md" 'not a gate|不是.*gate|非.*gate' "parser migration follow-up is not a delivery gate"
require_contains "docs/parser-migration-follow-up.md" 'validate-role-review-packet\.py' "parser migration follow-up lists high-risk validator candidates"
require_contains "docs/parser-migration-follow-up.md" 'validate-reviewer-assessment\.py' "parser migration follow-up lists reviewer assessment parser candidate"

if python3 "$ROOT/starter-pack/scripts/render-hooks.py" \
  --manifest "$ROOT/starter-pack/workflow.manifest.yaml" \
  --profile full \
  --project-dir "$ROOT/starter-pack/project" \
  >"$WORK_DIR/render-hooks-full.json"; then
  pass "render-hooks full profile runs"
else
  fail "render-hooks full profile runs"
fi

NON_GIT_APPLY_DIR="$(mktemp -d)"
if bash "$ROOT/starter-pack/scripts/apply-starter-pack.sh" \
  --project-dir "$NON_GIT_APPLY_DIR" \
  --profile full \
  --merge-hooks \
  --dry-run \
  >"$WORK_DIR/apply-non-git-hooks.out" 2>"$WORK_DIR/apply-non-git-hooks.err"; then
  pass "apply dry-run supports non-git merge hooks"
else
  fail "apply dry-run supports non-git merge hooks"
fi

if grep -Fq "root_strategy=workspace-absolute" "$WORK_DIR/apply-non-git-hooks.out"; then
  pass "apply auto-selects workspace-absolute hooks for non-git target"
else
  fail "apply auto-selects workspace-absolute hooks for non-git target"
fi
rm -rf "$NON_GIT_APPLY_DIR"

SYNC_AUDIT_PROJECT="$(mktemp -d)"
mkdir -p "$SYNC_AUDIT_PROJECT/.codex"
printf 'old project AGENTS\n' >"$SYNC_AUDIT_PROJECT/AGENTS.md"
printf '# project-specific gitignore\n' >"$SYNC_AUDIT_PROJECT/.gitignore"
cat >"$SYNC_AUDIT_PROJECT/.codex/hooks.json" <<'JSON'
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "sh \"$(git rev-parse --show-toplevel)/.agents/scripts/hook-dispatch.sh\" session-start"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash \"/.agents/scripts/hook-dispatch.sh\" user-prompt-submit"
          }
        ]
      }
    ]
  }
}
JSON
SYNC_AUDIT_CODEX_HOME="$(mktemp -d)"
mkdir -p "$SYNC_AUDIT_CODEX_HOME/plugins/cache/superpowers-marketplace/superpowers/6.1.1/hooks"
cat >"$SYNC_AUDIT_CODEX_HOME/plugins/cache/superpowers-marketplace/superpowers/6.1.1/hooks/hooks.json" <<'JSON'
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "\"${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.cmd\" session-start"
          }
        ]
      }
    ]
  }
}
JSON
if python3 "$ROOT/starter-pack/scripts/workflow-sync-audit.py" \
  --project-dir "$SYNC_AUDIT_PROJECT" \
  --profile full \
  --codex-home "$SYNC_AUDIT_CODEX_HOME" \
  --strict \
  >"$WORK_DIR/workflow-sync-audit.json" 2>"$WORK_DIR/workflow-sync-audit.err"; then
  fail "workflow-sync-audit strict fails on drifted non-git target"
else
  pass "workflow-sync-audit strict fails on drifted non-git target"
fi

if python3 - "$WORK_DIR/workflow-sync-audit.json" <<'PY'
import json
import sys
from pathlib import Path

payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert payload["report_only"] is True
assert payload["state_source"] is False
assert payload["runner"] is False
assert payload["writes_default"] is False
assert isinstance(payload.get("warning_groups"), dict), payload
assert isinstance(payload.get("scan_budget"), dict), payload
assert payload["sync_drift"]["missing_expected_files"], payload
assert "AGENTS.md" in payload["sync_drift"]["changed_workflow_files"], payload["sync_drift"]
assert ".gitignore" not in payload["sync_drift"]["changed_workflow_files"], payload["sync_drift"]
assert ".gitignore" in payload["sync_drift"]["protected_project_file_drift"], payload["sync_drift"]
assert ".gitignore" in payload["warning_groups"].get("protected_project_drift", []), payload["warning_groups"]
assert any("workflow-controlled files differ" in item for item in payload["errors"]), payload["errors"]
hook_issue_kinds = {issue["kind"] for issue in payload["hooks"]["issues"]}
assert "git-root-hook-on-non-git-target" in hook_issue_kinds, hook_issue_kinds
assert "root-slash-agents-dispatcher-hook" in hook_issue_kinds, hook_issue_kinds
for issue in payload["hooks"]["issues"]:
    assert "command" not in issue, issue
    assert "command_sha256" in issue or issue["kind"] == "hooks-json-missing", issue
external_issue_kinds = {issue["kind"] for issue in payload["external_hooks"]["issues"]}
assert "superpowers-claude-plugin-root-unset" in external_issue_kinds, external_issue_kinds
assert payload["project"]["git_root"] is None
PY
then
  pass "workflow-sync-audit reports missing files, hook strategy, and external hook env risk"
else
  fail "workflow-sync-audit reports missing files, hook strategy, and external hook env risk"
fi
rm -rf "$SYNC_AUDIT_PROJECT" "$SYNC_AUDIT_CODEX_HOME"

SYNC_AUDIT_CODEX_FILE_PROJECT="$(mktemp -d)"
printf 'not a directory\n' >"$SYNC_AUDIT_CODEX_FILE_PROJECT/.codex"
if python3 "$ROOT/starter-pack/scripts/workflow-sync-audit.py" \
  --project-dir "$SYNC_AUDIT_CODEX_FILE_PROJECT" \
  --profile full \
  --format json \
  >"$WORK_DIR/workflow-sync-audit-codex-file.json" 2>"$WORK_DIR/workflow-sync-audit-codex-file.err"; then
  if python3 - "$WORK_DIR/workflow-sync-audit-codex-file.json" <<'PY'
import json
import sys
from pathlib import Path

payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
hook_issue_kinds = {issue["kind"] for issue in payload["hooks"]["issues"]}
assert "hooks-json-unreadable" in hook_issue_kinds, payload["hooks"]
assert payload["report_only"] is True
assert payload["scan_budget"]["truncated"] in {True, False}
PY
  then
    pass "workflow-sync-audit reports .codex file as hook issue without crashing"
  else
    fail "workflow-sync-audit reports .codex file as hook issue without crashing"
  fi
else
  fail "workflow-sync-audit reports .codex file as hook issue without crashing"
fi
rm -rf "$SYNC_AUDIT_CODEX_FILE_PROJECT"

if python3 -m json.tool "$WORK_DIR/render-hooks-full.json" >/dev/null 2>&1; then
  pass "render-hooks outputs valid JSON"
else
  fail "render-hooks outputs valid JSON"
fi

# The committed full-profile hooks.json and the manifest-rendered output are
# two sources for the same contract; assert semantic equality so drift in
# either one turns red instead of shipping silently.
if python3 - "$WORK_DIR/render-hooks-full.json" "$ROOT/starter-pack/profiles/full/project/.codex/hooks.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    rendered = json.load(fh)
with open(sys.argv[2], encoding="utf-8") as fh:
    static = json.load(fh)
sys.exit(0 if rendered == static else 1)
PY
then
  pass "render-hooks output matches committed full profile hooks.json"
else
  fail "render-hooks output matches committed full profile hooks.json"
fi

if python3 - "$WORK_DIR/render-hooks-full.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)

pre = data["hooks"].get("PreToolUse", [])
assert pre, "missing PreToolUse"
expected_pre = {"Bash": "pre-bash", "apply_patch": "pre-edit"}
assert {entry.get("matcher") for entry in pre} == set(expected_pre), pre
for entry in pre:
    matcher = entry.get("matcher")
    for hook in entry.get("hooks", []):
        command = hook.get("command", "")
        assert "hook-dispatch.sh" in command and expected_pre[matcher] in command, command

post = data["hooks"].get("PostToolUse", [])
assert post, "missing PostToolUse"
expected_post = {"Bash": "post-bash", "apply_patch": "post-edit"}
assert {entry.get("matcher") for entry in post} == set(expected_post), post
for entry in post:
    matcher = entry.get("matcher")
    for hook in entry.get("hooks", []):
        command = hook.get("command", "")
        assert "hook-dispatch.sh" in command and expected_post[matcher] in command, command
PY
then
  pass "render-hooks uses narrow Bash and apply_patch tool hooks"
else
  fail "render-hooks uses narrow Bash and apply_patch tool hooks"
fi

cat >"$WORK_DIR/existing-hooks.json" <<'JSON'
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "echo keep-me"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "sh .agents/scripts/hook-dispatch.sh post-write"
          }
        ]
      }
    ]
  }
}
JSON

if python3 "$ROOT/starter-pack/scripts/merge-hooks.py" \
  --existing "$WORK_DIR/existing-hooks.json" \
  --incoming "$WORK_DIR/render-hooks-full.json" \
  >"$WORK_DIR/merged-hooks.json" 2>"$WORK_DIR/merge-hooks.warn"; then
  pass "merge-hooks runs"
else
  fail "merge-hooks runs"
fi

if python3 - "$WORK_DIR/merged-hooks.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)

commands = []
pre_entries = data["hooks"].get("PreToolUse", [])
assert pre_entries, "missing PreToolUse"
assert {entry.get("matcher") for entry in pre_entries} == {"Bash", "apply_patch"}, pre_entries
for entries in data["hooks"].values():
    for entry in entries:
        for hook in entry.get("hooks", []):
            commands.append(hook.get("command", ""))

assert "echo keep-me" in commands
assert any("session-start" in command for command in commands)
assert any("pre-bash" in command for command in commands)
assert any("pre-edit" in command for command in commands)
assert not any("post-write" in command for command in commands)
PY
then
  pass "merge-hooks preserves unknown hooks and replaces managed hooks"
else
  fail "merge-hooks preserves unknown hooks and replaces managed hooks"
fi

if grep -q 'legacy alias matcher Write|Edit is runtime-supported but remains unmanaged' "$WORK_DIR/merge-hooks.warn"; then
  pass "merge-hooks explains legacy Write|Edit alias overlap"
else
  fail "merge-hooks explains legacy Write|Edit alias overlap"
fi

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nStarter pack contract failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nStarter pack contract passed\n'
