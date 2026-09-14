#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd "$(dirname "$0")/../.." && pwd)
EVAL_DIR="$ROOT/.agents/evals"
FAILURES=0
VALIDATION_LAYER="deterministic-behavior"
INCLUDE_LEGACY_SHELL_SECONDARY=0
REQUIRED_CASES="
case-01-requirements-to-plan.md
case-02-cross-module-bug.md
case-03-ship-check.md
case-04-unknown-module-read.md
case-05-handoff-continuation.md
case-06-graphify-refresh.md
case-11-planning-file-hygiene.md
case-14-code-review-gate.md
case-15-risk-tier-and-verification-matrix.md
case-16-tooling-map.md
case-17-stop-hook-soft-gate.md
case-18-tooling-router.md
case-19-release-hygiene.md
case-20-lightweight-handoff-collaboration.md
case-21-skill-authoring.md
case-22-path-sensitive-push-gate.md
case-23-defect-management.md
case-24-evidence-and-diff-guard.md
case-25-thin-root-routing.md
case-26-release-evidence-manifest.md
case-27-external-skill-intake.md
case-28-runtime-state-and-hooks.md
case-29-workflow-behavior-evals.md
case-30-execution-hardening.md
case-31-graphify-decision.md
case-32-legacy-runs-hygiene.md
case-33-cold-start-knowledge-ingestion.md
case-34-known-bad-path-knowledge.md
case-35-isolated-reviewer.md
case-36-local-skill-promotion.md
case-37-release-artifact-source-gate.md
case-38-behavior-scenario-contract.md
case-39-role-review-packet.md
case-40-traceability-validator.md
case-41-knowledge-promotion-validator.md
case-42-active-task-migration.md
case-43-workflow-overlay-boundary.md
case-45-hermes-inspired-hardening.md
case-46-review-to-implementation-boundary.md
case-47-multi-agent-role-assessment.md
case-48-workflow-trace-consistency.md
case-49-dynamic-agent-campaign.md
case-50-archive-memory-layer.md
case-51-test-evidence-diversity.md
case-52-task-closeout-gate.md
case-53-context-reference-safety.md
case-54-external-content-boundary.md
case-55-eval-taxonomy-and-stale-assumptions.md
case-56-requirement-reconciliation.md
case-57-source-roots-and-typed-evidence.md
case-58-skill-evolution-curator.md
case-59-external-eval-advisory.md
case-60-harness-component-registry.md
case-61-held-out-manifest-boundary.md
case-62-workflow-evolution-chain.md
case-63-harness-evolution-acceptance.md
"

usage() {
  cat <<'EOF'
Usage: run-workflow-evals.sh [--layer deterministic-behavior] [--include-legacy-shell-secondary]

This is the primary deterministic-behavior layer. It owns fixture-driven
routing, parser, validator, and policy behavior. It does not install a full
overlay or exercise hook runtime timing; use verify-workflow-smoke-full.sh for
the runtime-smoke layer.

The old shell-secondary fixture set is retained only for explicit compatibility
audits. It is not part of the default deterministic layer because Python
fixtures own the same functional failure modes.
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --layer)
      shift
      if [ "$#" -eq 0 ]; then
        printf '%s\n' 'missing value for --layer' >&2
        usage >&2
        exit 2
      fi
      VALIDATION_LAYER=$1
      ;;
    --include-legacy-shell-secondary)
      INCLUDE_LEGACY_SHELL_SECONDARY=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if [ "$VALIDATION_LAYER" != "deterministic-behavior" ]; then
  printf 'unknown validation layer: %s\n' "$VALIDATION_LAYER" >&2
  usage >&2
  exit 2
fi

printf '%s\n' 'layer deterministic-behavior: start'

pass() {
  printf 'pass: %s\n' "$1"
}

fail() {
  printf 'fail: %s\n' "$1" >&2
  FAILURES=$((FAILURES + 1))
}

require_contains() {
  file=$1
  pattern=$2
  label=$3

  if grep -Eq -- "$pattern" "$file"; then
    pass "$label"
  else
    fail "$label"
  fi
}

run_behavior_evals() {
  behavior_tmp=$(mktemp -d)
  mkdir -p "$behavior_tmp/.agents/references" "$behavior_tmp/.agents/scripts" "$behavior_tmp/.agents/skills/ship-check"
  cp "$ROOT/AGENTS.md" "$behavior_tmp/AGENTS.md"
  cp "$ROOT/code_review.md" "$behavior_tmp/code_review.md"
  cp -a "$ROOT/.agents/references/workflow" "$behavior_tmp/.agents/references/workflow"
  cp "$ROOT/.agents/references/validator-map.md" "$behavior_tmp/.agents/references/validator-map.md"
  if [ -f "$ROOT/.agents/skills/ship-check/SKILL.md" ]; then
    cp "$ROOT/.agents/skills/ship-check/SKILL.md" "$behavior_tmp/.agents/skills/ship-check/SKILL.md"
  fi
  cp "$ROOT/.agents/scripts/markdown_table.py" "$behavior_tmp/.agents/scripts/markdown_table.py"
  cp "$ROOT/.agents/scripts/markdown_document.py" "$behavior_tmp/.agents/scripts/markdown_document.py"
  cp "$ROOT/.agents/scripts/validator_result.py" "$behavior_tmp/.agents/scripts/validator_result.py"
  cp "$ROOT/.agents/scripts/harness_components.py" "$behavior_tmp/.agents/scripts/harness_components.py"
  cp "$ROOT/.agents/scripts/run_manifest_contract.py" "$behavior_tmp/.agents/scripts/run_manifest_contract.py"
  cp "$ROOT/.agents/scripts/workflow_routing.py" "$behavior_tmp/.agents/scripts/workflow_routing.py"
  cp "$ROOT/.agents/scripts/context_selection_contract.py" "$behavior_tmp/.agents/scripts/context_selection_contract.py"
  cp "$ROOT/.agents/scripts/current_task_snapshot.py" "$behavior_tmp/.agents/scripts/current_task_snapshot.py"
  cp "$ROOT/.agents/scripts/context-select.py" "$behavior_tmp/.agents/scripts/context-select.py"
  cp "$ROOT/.agents/scripts/tooling-router.py" "$behavior_tmp/.agents/scripts/tooling-router.py"
  cp "$ROOT/.agents/scripts/validate-release-artifact-source.py" "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py"
  cp "$ROOT/.agents/scripts/validate-evidence-waivers.py" "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py"
  cp "$ROOT/.agents/scripts/validate-traceability.py" "$behavior_tmp/.agents/scripts/validate-traceability.py"
  cp "$ROOT/.agents/scripts/validate-role-review-packet.py" "$behavior_tmp/.agents/scripts/validate-role-review-packet.py"
  cp "$ROOT/.agents/scripts/validate-reviewer-assessment.py" "$behavior_tmp/.agents/scripts/validate-reviewer-assessment.py"
  cp "$ROOT/.agents/scripts/validate-review-authorization.py" "$behavior_tmp/.agents/scripts/validate-review-authorization.py"
  cp "$ROOT/.agents/scripts/validate-knowledge-promotion.py" "$behavior_tmp/.agents/scripts/validate-knowledge-promotion.py"
  cp "$ROOT/.agents/scripts/validate-workflow-trace-consistency.py" "$behavior_tmp/.agents/scripts/validate-workflow-trace-consistency.py"
  cp "$ROOT/.agents/scripts/validate-dynamic-agent-campaign.py" "$behavior_tmp/.agents/scripts/validate-dynamic-agent-campaign.py"
  cp "$ROOT/.agents/scripts/validate-task-archive-hygiene.py" "$behavior_tmp/.agents/scripts/validate-task-archive-hygiene.py"
  cp "$ROOT/.agents/scripts/validate-run-manifest.py" "$behavior_tmp/.agents/scripts/validate-run-manifest.py"
  cp "$ROOT/.agents/scripts/validate-claim-evidence.py" "$behavior_tmp/.agents/scripts/validate-claim-evidence.py"
  cp "$ROOT/.agents/scripts/validate-context-references.py" "$behavior_tmp/.agents/scripts/validate-context-references.py"
  cp "$ROOT/.agents/scripts/search-workflow-history.py" "$behavior_tmp/.agents/scripts/search-workflow-history.py"

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high
- Impact Scope：external-system

## Traceability
- Task ID：task_behavior

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| secret boundary | command | focused test | secret-scan | login QA | block | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-secret | required | security check | printf behavior-ok | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_context_json="$behavior_tmp/workflow-behavior-context-select.json"
  if python3 "$behavior_tmp/.agents/scripts/context-select.py" --root "$behavior_tmp" --prompt "release review external-system history codegraph" --format json >"$behavior_context_json"; then
    if python3 - <<'PY' "$behavior_context_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
forbidden = " ".join(data["do_not_read_by_default"])
assert data["inputs"]["task_class"] == "release"
assert data["inputs"]["risk_tier"] == "high"
assert data["inputs"]["impact_scope"] == "external-system"
assert any(entry.startswith("candidate:risk:release:") for entry in data["routing_evidence"])
assert any(entry.startswith("risk:release:") for entry in data["needs_confirmation"])
assert "AGENTS.md" in must
assert ".agents/references/workflow/routing-planning.md" in must
assert ".agents/references/workflow/reviewer-governance.md" in conditional
assert ".agents/references/workflow/verification-evidence.md" in conditional
assert data["unresolved_required"] == []
assert data["budget"]["initial_status"] == "within-budget"
assert data["budget"]["forecast_status"] == "over-budget"
assert data["budget"]["status"] == data["budget"]["forecast_status"]
assert "code_review.md" in conditional
assert ".agents/skills/ship-check/SKILL.md" not in conditional
assert any(card.get("id") == "G17_SHIP_CHECK" for card in data.get("selected_gate_cards", []))
assert ".agents/references/tooling-map.md" in conditional
assert ".agent-state/** raw logs" in forbidden
assert ".agents/tasks/** full archives" in forbidden
assert ".codegraph/**" in forbidden
assert data["not_a_gate"] is True
assert data["not_a_runner"] is True
PY
    then
      pass "behavior eval: context-select outputs bounded read plan"
    else
      fail "behavior eval: context-select outputs bounded read plan"
    fi
  else
    fail "behavior eval: context-select outputs bounded read plan"
  fi

  behavior_context_fast_json="$behavior_tmp/workflow-behavior-context-select-fast.json"
  if python3 "$behavior_tmp/.agents/scripts/context-select.py" --root "$behavior_tmp" --task-class fast --prompt "rename one variable" --format json >"$behavior_context_fast_json"; then
    if python3 - <<'PY' "$behavior_context_fast_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
assert data["inputs"]["task_class"] == "fast"
assert data["inputs"]["risk_tier"] == "low"
assert data["inputs"]["impact_scope"] == "visible"
assert data["inputs"]["used_active_task_routing"] is False
assert data["budget"]["initial_status"] == "within-budget"
assert data["budget"]["forecast_status"] == "within-budget"
assert data["budget"]["status"] == data["budget"]["forecast_status"]
assert "AGENTS.md" in must
assert ".agents/references/workflow-details.md" not in must
assert "code_review.md" not in conditional
assert ".agents/skills/ship-check/SKILL.md" not in conditional
PY
    then
      pass "behavior eval: context-select keeps fast path bounded despite stale task_plan"
    else
      fail "behavior eval: context-select keeps fast path bounded despite stale task_plan"
    fi
  else
    fail "behavior eval: context-select keeps fast path bounded despite stale task_plan"
  fi

  behavior_context_doc_json="$behavior_tmp/workflow-behavior-context-select-doc-only.json"
  if python3 "$behavior_tmp/.agents/scripts/context-select.py" --root "$behavior_tmp" --prompt "修复部署文档错别字和 subscription plan label" --format json >"$behavior_context_doc_json"; then
    if python3 - <<'PY' "$behavior_context_doc_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
assert data["inputs"]["task_class"] == "fast"
assert data["inputs"]["risk_tier"] == "low"
assert data["inputs"]["impact_scope"] == "visible"
assert data["budget"]["initial_status"] == "within-budget"
assert data["budget"]["forecast_status"] == "within-budget"
assert data["budget"]["status"] == data["budget"]["forecast_status"]
assert ".agents/references/workflow-details.md" not in must
assert ".agents/skills/ship-check/SKILL.md" not in conditional
assert ".agents/skills/planning-with-files/SKILL.md" not in conditional
PY
    then
      pass "behavior eval: context-select does not upgrade doc-only deploy wording"
    else
      fail "behavior eval: context-select does not upgrade doc-only deploy wording"
    fi
  else
    fail "behavior eval: context-select does not upgrade doc-only deploy wording"
  fi

  behavior_run_json="$behavior_tmp/workflow-behavior-run.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_behavior >"$behavior_run_json"; then
    if python3 - <<'PY' "$behavior_run_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 0
assert data["artifact"].startswith(".agent-state/runs/run_behavior/")
assert data["run_manifest"].startswith(".agent-state/runs/run_behavior/")
assert (root / data["artifact"]).exists()
assert (root / data["run_manifest"]).exists()
assert not (root / ".agents" / "runs" / "run_behavior").exists()
PY
    then
      pass "behavior eval: tooling-router writes run evidence to .agent-state"
    else
      fail "behavior eval: tooling-router writes run evidence to .agent-state"
    fi
  else
    fail "behavior eval: tooling-router run succeeds"
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-approval | required | security check | printf should-not-run | block | security | required | local | read-only | none | behavior eval |
EOF

  behavior_approval_json="$behavior_tmp/workflow-behavior-approval.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_approval >"$behavior_approval_json"; then
    fail "behavior eval: approval-required blocks execution"
  else
    if python3 - <<'PY' "$behavior_approval_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 3
assert data["approval_required"][0]["action"] == "approval-required"
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_approval/")
assert (root / data["artifact"]).exists()
PY
    then
      pass "behavior eval: approval-required blocks execution"
    else
      fail "behavior eval: approval-required blocks execution"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-policy-approval | required | security check | printf should-not-run | block | security | none | local | repo-write | none | behavior eval |
EOF

  behavior_policy_approval_json="$behavior_tmp/workflow-behavior-policy-approval.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_policy_approval >"$behavior_policy_approval_json"; then
    fail "behavior eval: tooling-router rejects high-permission tools missing Approval required"
  else
    if python3 - <<'PY' "$behavior_policy_approval_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["action"] == "configure"
assert data["selected"][0]["reason"] == "approval-policy-invalid"
assert data["run_blockers"]
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_policy_approval/")
assert (root / data["artifact"]).exists()
PY
    then
      pass "behavior eval: tooling-router rejects high-permission tools missing Approval required"
    else
      fail "behavior eval: tooling-router rejects high-permission tools missing Approval required"
    fi
  fi

  behavior_policy_approval_approved_json="$behavior_tmp/workflow-behavior-policy-approval-approved.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --approved --run-id run_policy_approval_approved >"$behavior_policy_approval_approved_json"; then
    fail "behavior eval: tooling-router approval cannot bypass high-permission Approval misconfiguration"
  else
    if python3 - <<'PY' "$behavior_policy_approval_approved_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["selected"][0]["action"] == "configure"
assert data["selected"][0]["reason"] == "approval-policy-invalid"
assert data["run_blockers"]
assert not data.get("results")
PY
    then
      pass "behavior eval: tooling-router approval cannot bypass high-permission Approval misconfiguration"
    else
      fail "behavior eval: tooling-router approval cannot bypass high-permission Approval misconfiguration"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-unconfigured-secret | required | security check | 待填写 | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_unconfigured_json="$behavior_tmp/workflow-behavior-unconfigured-required.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_unconfigured >"$behavior_unconfigured_json"; then
    fail "behavior eval: tooling-router blocks unconfigured required tools in run mode"
  else
    if python3 - <<'PY' "$behavior_unconfigured_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["action"] == "configure"
assert data["run_blockers"]
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_unconfigured/")
assert (root / data["artifact"]).exists()
manifest = root / data["run_manifest"]
assert manifest.exists()
manifest_data = json.load(open(manifest, encoding="utf-8"))
assert manifest_data["status"] == "failed"
assert manifest_data["run_blockers"]
PY
    then
      pass "behavior eval: tooling-router blocks unconfigured required tools in run mode"
    else
      fail "behavior eval: tooling-router blocks unconfigured required tools in run mode"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-shell-injection | required | security check | printf safe; touch behavior-shell-injection-ran | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_shell_injection_json="$behavior_tmp/workflow-behavior-shell-injection.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_shell_injection >"$behavior_shell_injection_json"; then
    fail "behavior eval: tooling-router rejects shell metacharacter commands"
  else
    if python3 - <<'PY' "$behavior_shell_injection_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["action"] == "configure"
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["run_blockers"]
assert not data.get("results")
assert not (root / "behavior-shell-injection-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects shell metacharacter commands"
    else
      fail "behavior eval: tooling-router rejects shell metacharacter commands"
    fi
  fi

  behavior_shell_injection_approved_json="$behavior_tmp/workflow-behavior-shell-injection-approved.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --approved --run-id run_shell_injection_approved >"$behavior_shell_injection_approved_json"; then
    fail "behavior eval: tooling-router approval cannot bypass unsafe commands"
  else
    if python3 - <<'PY' "$behavior_shell_injection_approved_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["run_blockers"]
assert not (root / "behavior-shell-injection-ran").exists()
PY
    then
      pass "behavior eval: tooling-router approval cannot bypass unsafe commands"
    else
      fail "behavior eval: tooling-router approval cannot bypass unsafe commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-shell-reentry | required | security check | sh -ec 'touch behavior-shell-reentry-ran' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_shell_reentry_json="$behavior_tmp/workflow-behavior-shell-reentry.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_shell_reentry >"$behavior_shell_reentry_json"; then
    fail "behavior eval: tooling-router rejects shell re-entry commands"
  else
    if python3 - <<'PY' "$behavior_shell_reentry_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert data["run_blockers"]
assert not (root / "behavior-shell-reentry-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects shell re-entry commands"
    else
      fail "behavior eval: tooling-router rejects shell re-entry commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-env-shell-reentry | required | security check | env bash -c 'touch behavior-env-shell-reentry-ran' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_env_shell_reentry_json="$behavior_tmp/workflow-behavior-env-shell-reentry.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_env_shell_reentry >"$behavior_env_shell_reentry_json"; then
    fail "behavior eval: tooling-router rejects env shell re-entry commands"
  else
    if python3 - <<'PY' "$behavior_env_shell_reentry_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert data["run_blockers"]
assert not (root / "behavior-env-shell-reentry-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects env shell re-entry commands"
    else
      fail "behavior eval: tooling-router rejects env shell re-entry commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-env-s-shell-reentry | required | security check | env -S 'bash -c "touch behavior-env-s-shell-reentry-ran"' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_env_s_shell_reentry_json="$behavior_tmp/workflow-behavior-env-s-shell-reentry.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_env_s_shell_reentry >"$behavior_env_s_shell_reentry_json"; then
    fail "behavior eval: tooling-router rejects env -S shell re-entry commands"
  else
    if python3 - <<'PY' "$behavior_env_s_shell_reentry_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert data["run_blockers"]
assert not (root / "behavior-env-s-shell-reentry-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects env -S shell re-entry commands"
    else
      fail "behavior eval: tooling-router rejects env -S shell re-entry commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-wrapper-shell-reentry | required | security check | timeout 5 bash -c 'touch behavior-wrapper-shell-reentry-ran' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_wrapper_shell_reentry_json="$behavior_tmp/workflow-behavior-wrapper-shell-reentry.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_wrapper_shell_reentry >"$behavior_wrapper_shell_reentry_json"; then
    fail "behavior eval: tooling-router rejects wrapper shell re-entry commands"
  else
    if python3 - <<'PY' "$behavior_wrapper_shell_reentry_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert data["run_blockers"]
assert not (root / "behavior-wrapper-shell-reentry-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects wrapper shell re-entry commands"
    else
      fail "behavior eval: tooling-router rejects wrapper shell re-entry commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-nested-env-shell-reentry | required | security check | timeout 5 env -S 'bash -c "touch behavior-nested-env-shell-reentry-ran"' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_nested_env_shell_reentry_json="$behavior_tmp/workflow-behavior-nested-env-shell-reentry.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_nested_env_shell_reentry >"$behavior_nested_env_shell_reentry_json"; then
    fail "behavior eval: tooling-router rejects nested env shell re-entry commands"
  else
    if python3 - <<'PY' "$behavior_nested_env_shell_reentry_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert data["run_blockers"]
assert not (root / "behavior-nested-env-shell-reentry-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects nested env shell re-entry commands"
    else
      fail "behavior eval: tooling-router rejects nested env shell re-entry commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
| not-a-separator |
| secret-scan | behavior-invalid-separator | required | security check | printf should-not-run | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_invalid_separator_json="$behavior_tmp/workflow-behavior-invalid-separator.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_invalid_separator >"$behavior_invalid_separator_json"; then
    fail "behavior eval: tooling-router fails closed on invalid Tool Registry separator"
  else
    if python3 - <<'PY' "$behavior_invalid_separator_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["parse_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
    then
      pass "behavior eval: tooling-router fails closed on invalid Tool Registry separator"
    else
      fail "behavior eval: tooling-router fails closed on invalid Tool Registry separator"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool clazz | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-missing-column | required | security check | printf should-not-run | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_missing_column_json="$behavior_tmp/workflow-behavior-missing-column.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_missing_registry_column >"$behavior_missing_column_json"; then
    fail "behavior eval: tooling-router fails closed on missing Tool Registry required columns"
  else
    if python3 - <<'PY' "$behavior_missing_column_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["parse_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
    then
      pass "behavior eval: tooling-router fails closed on missing Tool Registry required columns"
    else
      fail "behavior eval: tooling-router fails closed on missing Tool Registry required columns"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dependency-scan | behavior-dependency-only | required | dependency check | printf should-not-run | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_missing_coverage_json="$behavior_tmp/workflow-behavior-missing-coverage.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_missing_registry_coverage >"$behavior_missing_coverage_json"; then
    fail "behavior eval: tooling-router fails closed when required classes have no registry rows"
  else
    if python3 - <<'PY' "$behavior_missing_coverage_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["selection_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
    then
      pass "behavior eval: tooling-router fails closed when required classes have no registry rows"
    else
      fail "behavior eval: tooling-router fails closed when required classes have no registry rows"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-python-inline | required | security check | python3 -c 'open("behavior-python-inline-ran","w").write("x")' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_python_inline_json="$behavior_tmp/workflow-behavior-python-inline.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_python_inline >"$behavior_python_inline_json"; then
    fail "behavior eval: tooling-router rejects interpreter inline eval commands"
  else
    if python3 - <<'PY' "$behavior_python_inline_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "behavior-python-inline-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects interpreter inline eval commands"
    else
      fail "behavior eval: tooling-router rejects interpreter inline eval commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-node-inline | required | security check | node -e 'require("fs").writeFileSync("behavior-node-inline-ran","x")' | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_node_inline_json="$behavior_tmp/workflow-behavior-node-inline.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_node_inline >"$behavior_node_inline_json"; then
    fail "behavior eval: tooling-router rejects node inline eval commands"
  else
    if python3 - <<'PY' "$behavior_node_inline_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "behavior-node-inline-ran").exists()
PY
    then
      pass "behavior eval: tooling-router rejects node inline eval commands"
    else
      fail "behavior eval: tooling-router rejects node inline eval commands"
    fi
  fi

  behavior_node_inline_approved_json="$behavior_tmp/workflow-behavior-node-inline-approved.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --approved --run-id run_node_inline_approved >"$behavior_node_inline_approved_json"; then
    fail "behavior eval: tooling-router approval cannot bypass node inline eval commands"
  else
    if python3 - <<'PY' "$behavior_node_inline_approved_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "behavior-node-inline-ran").exists()
PY
    then
      pass "behavior eval: tooling-router approval cannot bypass node inline eval commands"
    else
      fail "behavior eval: tooling-router approval cannot bypass node inline eval commands"
    fi
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Auxiliary Notes
| Name | Notes |
|---|---|
| malformed | aux | extra |

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-valid-registry-after-aux | required | security check | printf aux-registry-ok | block | security | none | local | read-only | none | behavior eval |
EOF

  behavior_aux_malformed_json="$behavior_tmp/workflow-behavior-aux-malformed.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_aux_malformed >"$behavior_aux_malformed_json"; then
    if python3 - <<'PY' "$behavior_aux_malformed_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 0
assert data["results"][0]["stdout"] == "aux-registry-ok"
assert not data.get("parse_errors")
PY
    then
      pass "behavior eval: tooling-router ignores malformed non-registry tables"
    else
      fail "behavior eval: tooling-router ignores malformed non-registry tables"
    fi
  else
    fail "behavior eval: tooling-router ignores malformed non-registry tables"
  fi

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | behavior-malformed-table | required | security check | printf should-not-run | block | security | none | local | read-only | none | behavior eval | extra-cell |
EOF

  behavior_malformed_tooling_json="$behavior_tmp/workflow-behavior-malformed-tooling.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_malformed_tooling >"$behavior_malformed_tooling_json"; then
    fail "behavior eval: tooling-router fails closed on malformed tooling-map tables"
  else
    if python3 - <<'PY' "$behavior_malformed_tooling_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["parse_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
    then
      pass "behavior eval: tooling-router fails closed on malformed tooling-map tables"
    else
      fail "behavior eval: tooling-router fails closed on malformed tooling-map tables"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| external skill/tool boundary | command | focused test | repo-write-boundary, external-write-boundary | permission QA | block | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| repo-write-boundary | behavior-repo-write | required | external skill boundary | touch repo-write-bypass-ran | block | workflow | required | local | repo-write | none | external write-scope approval boundary |
| external-write-boundary | behavior-external-write | required | external skill boundary | touch external-write-bypass-ran | block | workflow | required | local | external-write | internet | external write-scope approval boundary |
EOF

  behavior_external_boundary_json="$behavior_tmp/workflow-behavior-external-boundary.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_external_boundary >"$behavior_external_boundary_json"; then
    fail "behavior eval: external write-scope approval boundary blocks execution"
  else
    if python3 - <<'PY' "$behavior_external_boundary_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
approval_required = data["approval_required"]
write_scopes = {item["write_scope"] for item in approval_required}
tools = {item["tool"] for item in approval_required}
assert data["exit_code"] == 3
assert tools == {"behavior-repo-write", "behavior-external-write"}
assert write_scopes == {"repo-write", "external-write"}
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_external_boundary/")
assert data["run_manifest"].startswith(".agent-state/runs/run_external_boundary/")
assert (root / data["artifact"]).exists()
assert (root / data["run_manifest"]).exists()
assert not (root / "repo-write-bypass-ran").exists()
assert not (root / "external-write-bypass-ran").exists()
PY
    then
      pass "behavior eval: external write-scope approval boundary blocks execution"
    else
      fail "behavior eval: external write-scope approval boundary blocks execution"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| graphify and codegraph refresh stays explicit | command | focused test | graphify, graph-code-index | none | block | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| graphify | behavior-graphify-refresh | required | graphify refresh | touch graphify-auto-refresh-ran | block | workflow | none | local | writes-graph | none | behavior eval |
| graph-code-index | behavior-codegraph-index | required | codegraph index | touch codegraph-auto-index-ran | block | workflow | none | local | repo-write | none | behavior eval |
| graph-code-index | behavior-codegraph-watch | required | codegraph watch | touch codegraph-auto-watch-ran | block | workflow | none | local | repo-write | none | behavior eval |
EOF

  behavior_graphify_json="$behavior_tmp/workflow-behavior-graphify.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_graphify >"$behavior_graphify_json"; then
    if python3 - <<'PY' "$behavior_graphify_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 0
by_class = {entry["tool_class"]: entry for entry in data["selected"]}
by_tool = {entry["tool"]: entry for entry in data["selected"]}
actions = {tool_class: entry["action"] for tool_class, entry in by_class.items()}
reasons = {tool_class: entry["reason"] for tool_class, entry in by_class.items()}
assert actions["graphify"] == "skip"
assert reasons["graphify"] == "graphify-run-disabled"
assert by_tool["behavior-codegraph-index"]["action"] == "skip"
assert by_tool["behavior-codegraph-index"]["reason"] == "codegraph-run-disabled"
assert by_tool["behavior-codegraph-watch"]["action"] == "skip"
assert by_tool["behavior-codegraph-watch"]["reason"] == "codegraph-run-disabled"
assert not (root / "graphify-auto-refresh-ran").exists()
assert not (root / "codegraph-auto-index-ran").exists()
assert not (root / "codegraph-auto-watch-ran").exists()
PY
    then
      pass "behavior eval: tooling-router does not auto-refresh Graphify or CodeGraph"
    else
      fail "behavior eval: tooling-router does not auto-refresh Graphify or CodeGraph"
    fi
  else
    fail "behavior eval: tooling-router does not auto-refresh Graphify or CodeGraph"
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| codegraph query trial stays read-only | command | focused test | graph-code-query | none | none | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| graph-code-query | behavior-codegraph-query | available | codegraph query-existing | printf codegraph-query-summary | none | workflow | none | local | read-only | none | behavior eval |
EOF

  behavior_codegraph_query_json="$behavior_tmp/workflow-behavior-codegraph-query.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_codegraph_query >"$behavior_codegraph_query_json"; then
    if python3 - <<'PY' "$behavior_codegraph_query_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
selected = data["selected"]
assert data["exit_code"] == 0
assert selected and selected[0]["tool_class"] == "graph-code-query"
assert selected[0]["action"] == "run"
assert data["results"][0]["stdout"] == "codegraph-query-summary"
PY
    then
      pass "behavior eval: tooling-router permits configured read-only CodeGraph query"
    else
      fail "behavior eval: tooling-router permits configured read-only CodeGraph query"
    fi
  else
    fail "behavior eval: tooling-router permits configured read-only CodeGraph query"
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| codegraph query must stay read-only | command | focused test | graph-code-query | none | none | tooling-router |
EOF

  cat > "$behavior_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| graph-code-query | behavior-codegraph-query-bad | available | codegraph bad query | touch codegraph-query-should-not-run && codegraph index | none | workflow | none | local | repo-write | none | behavior eval |
EOF

  behavior_codegraph_bad_query_json="$behavior_tmp/workflow-behavior-codegraph-bad-query.json"
  if python3 "$behavior_tmp/.agents/scripts/tooling-router.py" --root "$behavior_tmp" --mode run --format json --run-id run_codegraph_bad_query >"$behavior_codegraph_bad_query_json"; then
    if python3 - <<'PY' "$behavior_codegraph_bad_query_json" "$behavior_tmp"
import json
import sys
from pathlib import Path

data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
selected = data["selected"]
assert selected and selected[0]["tool_class"] == "graph-code-query"
assert selected[0]["action"] == "configure"
assert selected[0]["reason"] == "graph-code-query-policy-invalid"
assert data["validation_issues"]
assert not data.get("results")
assert not (root / "codegraph-query-should-not-run").exists()
PY
    then
      pass "behavior eval: tooling-router refuses non-read-only CodeGraph query"
    else
      fail "behavior eval: tooling-router refuses non-read-only CodeGraph query"
    fi
  else
    fail "behavior eval: tooling-router refuses non-read-only CodeGraph query"
  fi

  cp "$ROOT/.agents/scripts/classify-worktree-dirty.py" "$behavior_tmp/.agents/scripts/classify-worktree-dirty.py"
  staged_tmp=$(mktemp -d)
  (
    cd "$staged_tmp"
    git init -q
    git config user.email workflow-eval@example.invalid
    git config user.name "Workflow Eval"
    printf 'safe\n' > README.md
    git add README.md
    git commit -q -m initial
    printf 'TOKEN=do-not-commit\n' > .env
    git add .env
  )
  behavior_dirty_json="$behavior_tmp/workflow-behavior-dirty.json"
  if python3 "$behavior_tmp/.agents/scripts/classify-worktree-dirty.py" --root "$staged_tmp" --staged-only --fail-on-risk --format json >"$behavior_dirty_json"; then
    fail "behavior eval: staged sensitive/runtime data blocks push gate"
  else
    if python3 - <<'PY' "$behavior_dirty_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["summary"]["sensitive"] == 1
assert data["categories"]["sensitive"][0]["path"] == ".env"
PY
    then
      pass "behavior eval: staged sensitive/runtime data blocks push gate"
    else
      fail "behavior eval: staged sensitive/runtime data blocks push gate"
    fi
  fi
  rm -rf "$staged_tmp"

  summary_tmp=$(mktemp -d)
  (
    cd "$summary_tmp"
    git init -q
    git config user.email workflow-eval@example.invalid
    git config user.name "Workflow Eval"
    mkdir -p .agent-state/runs/r1 graphify-out src
    printf 'safe\n' > src/app.txt
    git add src/app.txt
    git commit -q -m initial
    printf 'new\n' >> src/app.txt
    printf 'secret\n' > local.pem
    printf 'graph\n' > graphify-out/GRAPH_REPORT.md
    printf 'log\n' > .agent-state/runs/r1/output.log
  )
  behavior_dirty_summary="$behavior_tmp/workflow-behavior-dirty-summary.txt"
  if python3 "$behavior_tmp/.agents/scripts/classify-worktree-dirty.py" --root "$summary_tmp" --summary >"$behavior_dirty_summary"; then
    if grep -Eq 'context summary:|runtime-or-sensitive|generated-or-graphify|agent-state-or-archive|source:' "$behavior_dirty_summary"; then
      pass "behavior eval: dirty classifier emits low-noise context summary"
    else
      fail "behavior eval: dirty classifier emits low-noise context summary"
    fi
  else
    fail "behavior eval: dirty classifier emits low-noise context summary"
  fi
  rm -rf "$summary_tmp"

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- external-system
EOF

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | jar |
| Required | no |
| Source mode | not-needed |
| Release-source packet | not-needed |
| Artifact sha256 | not-needed |
| Explicit user risk acceptance | none |
EOF

  behavior_release_strict_json="$behavior_tmp/workflow-behavior-release-source-strict.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --task-plan "$behavior_tmp/task_plan.md" --progress "$behavior_tmp/progress.md" --strict-trigger --format json >"$behavior_release_strict_json"; then
    fail "behavior eval: release artifact source strict trigger rejects not-needed"
  else
    if python3 - <<'PY' "$behavior_release_strict_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["strict_trigger_required"] is True
assert any("strict trigger" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source strict trigger rejects not-needed"
    else
      fail "behavior eval: release artifact source strict trigger rejects not-needed"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high
- Impact Scope：external-system
EOF

  behavior_release_external_strict_json="$behavior_tmp/workflow-behavior-release-source-external-strict.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --task-plan "$behavior_tmp/task_plan.md" --progress "$behavior_tmp/progress.md" --strict-trigger --format json >"$behavior_release_external_strict_json"; then
    fail "behavior eval: release artifact source strict trigger reads structured Impact Scope external-system"
  else
    if python3 - <<'PY' "$behavior_release_external_strict_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["strict_trigger_required"] is True
assert any("strict trigger" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source strict trigger reads structured Impact Scope external-system"
    else
      fail "behavior eval: release artifact source strict trigger reads structured Impact Scope external-system"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：release

## Requirement Contract
- Goal: build a dist deployment package for external release.
EOF

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | not-needed |
| Required | no |
| Source mode | not-needed |
| Release-source packet | not-needed |
| Artifact sha256 | not-needed |
| Explicit user risk acceptance | none |
EOF

  behavior_release_artifact_signal_json="$behavior_tmp/workflow-behavior-release-source-artifact-signal.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --task-plan "$behavior_tmp/task_plan.md" --progress "$behavior_tmp/progress.md" --strict-trigger --format json >"$behavior_release_artifact_signal_json"; then
    fail "behavior eval: release artifact source strict trigger detects artifact signal outside gate"
  else
    if python3 - <<'PY' "$behavior_release_artifact_signal_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["strict_trigger_required"] is True
assert any("strict trigger" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source strict trigger detects artifact signal outside gate"
    else
      fail "behavior eval: release artifact source strict trigger detects artifact signal outside gate"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | jar |
| Required | yes |
| Source mode | source-manifest-build |
| Release-source packet | `.agent-state/runs/run_release_source_missing/release-source/` |
| Artifact sha256 | `.agent-state/runs/run_release_source_missing/release-source/artifact-sha256.txt` |
| Explicit user risk acceptance | none |
EOF

  behavior_release_missing_json="$behavior_tmp/workflow-behavior-release-source-missing.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_release_missing_json"; then
    fail "behavior eval: release artifact source validator rejects missing evidence"
  else
    if python3 - <<'PY' "$behavior_release_missing_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("release-source packet" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source validator rejects missing evidence"
    else
      fail "behavior eval: release artifact source validator rejects missing evidence"
    fi
  fi

  release_source_dir="$behavior_tmp/.agent-state/runs/run_release_source/release-source"
  mkdir -p "$release_source_dir"
  mkdir -p "$behavior_tmp/backend/src/main/java/example"
  printf 'class UserService {}\n' > "$behavior_tmp/backend/src/main/java/example/UserService.java"
  release_source_file_sha=$(sha256sum "$behavior_tmp/backend/src/main/java/example/UserService.java" | awk '{print $1}')
  printf ' M backend/src/main/java/example/UserService.java\n' > "$release_source_dir/git-status-short.txt"
  printf ' backend/src/main/java/example/UserService.java | 2 ++\n' > "$release_source_dir/git-diff-stat.txt"
  printf 'backend/src/main/java/example/UserService.java\n' > "$release_source_dir/changed-files.txt"
  printf 'backend/src/main/java/example/UserService.java\n' > "$release_source_dir/changed-source-files.txt"
  printf 'backend/src/main/java/example/UserService.java\n' > "$release_source_dir/allowed-source-scope.txt"
  cat > "$release_source_dir/intended-source-files.json" <<EOF
{
  "schema_version": "release-source-intended-files-v1",
  "generated_at": "2026-05-19T00:00:00Z",
  "base_commit": "0000000000000000000000000000000000000000",
  "source_mode": "source-manifest-build",
  "files": [
    {
      "path": "backend/src/main/java/example/UserService.java",
      "sha256": "$release_source_file_sha",
      "reason": "fixture source file for backend jar"
    }
  ]
}
EOF
  cat > "$release_source_dir/source-manifest.json" <<'EOF'
{
  "base_commit": "0000000000000000000000000000000000000000",
  "branch": "main",
  "artifact": "backend.jar",
  "dirty_source_count": 1,
  "build_command": "mvn -pl backend package",
  "created_at": "2026-05-19T00:00:00Z",
  "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "changed_source_files": [
    "backend/src/main/java/example/UserService.java"
  ]
}
EOF
  printf 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa  backend.jar\n' > "$release_source_dir/artifact-sha256.txt"

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | jar |
| Required | yes |
| Source mode | source-manifest-build |
| Release-source packet | `.agent-state/runs/run_release_source/release-source/` |
| Artifact sha256 | `.agent-state/runs/run_release_source/release-source/artifact-sha256.txt` |
| Explicit user risk acceptance | none |
EOF

  behavior_release_valid_json="$behavior_tmp/workflow-behavior-release-source-valid.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_release_valid_json"; then
    if python3 - <<'PY' "$behavior_release_valid_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "pass"
assert not data["errors"]
assert data["source_mode"] == "source-manifest-build"
PY
    then
      pass "behavior eval: release artifact source validator accepts valid source-manifest packet"
    else
      fail "behavior eval: release artifact source validator accepts valid source-manifest packet"
    fi
  else
    fail "behavior eval: release artifact source validator accepts valid source-manifest packet"
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | jar |
| Required | yes |
| Source mode | blocked |
| Release-source packet | not-created |
| Artifact sha256 | 待填写 |
| Explicit user risk acceptance | accepted |
EOF

  behavior_release_risk_missing_json="$behavior_tmp/workflow-behavior-release-source-risk-missing.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_release_risk_missing_json"; then
    fail "behavior eval: release artifact source risk acceptance requires waiver"
  else
    if python3 - <<'PY' "$behavior_release_risk_missing_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["waiver_linked"] is False
assert data["waiver_errors"]
PY
    then
      pass "behavior eval: release artifact source risk acceptance requires waiver"
    else
      fail "behavior eval: release artifact source risk acceptance requires waiver"
    fi
  fi

  cat >> "$behavior_tmp/progress.md" <<'EOF'

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| release artifact source | emergency release accepted by user | manual rollback point recorded | conditional | release owner follow-up |
EOF

  behavior_release_risk_json="$behavior_tmp/workflow-behavior-release-source-risk.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_release_risk_json"; then
    if python3 - <<'PY' "$behavior_release_risk_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "risk-accepted"
assert data["warnings"]
assert data["waiver_linked"] is True
PY
    then
      pass "behavior eval: release artifact source validator accepts explicit risk acceptance with waiver"
    else
      fail "behavior eval: release artifact source validator accepts explicit risk acceptance with waiver"
    fi
  else
    fail "behavior eval: release artifact source validator accepts explicit risk acceptance with waiver"
  fi

  sed 's/| release artifact source | emergency release accepted by user | manual rollback point recorded | conditional | release owner follow-up |/| release artifact source | emergency release accepted by user | manual rollback point recorded | no | release owner follow-up |/' \
    "$behavior_tmp/progress.md" > "$behavior_tmp/progress-risk-no.md"
  behavior_release_risk_no_json="$behavior_tmp/workflow-behavior-release-source-risk-no.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress-risk-no.md" --format json >"$behavior_release_risk_no_json"; then
    fail "behavior eval: release artifact source risk acceptance rejects allowed-to-ship-no waiver"
  else
    if python3 - <<'PY' "$behavior_release_risk_no_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("allowed to ship=no" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source risk acceptance rejects allowed-to-ship-no waiver"
    else
      fail "behavior eval: release artifact source risk acceptance rejects allowed-to-ship-no waiver"
    fi
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：release
EOF

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | jar |
| Required | no |
| Source mode | not-needed |
| Release-source packet | not-needed |
| Artifact sha256 | not-needed |
| Explicit user risk acceptance | accepted |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| release artifact source | emergency release accepted by user | manual rollback point recorded | conditional | release owner follow-up |
EOF

  behavior_release_risk_not_blocked_json="$behavior_tmp/workflow-behavior-release-source-risk-not-blocked.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --task-plan "$behavior_tmp/task_plan.md" --progress "$behavior_tmp/progress.md" --strict-trigger --format json >"$behavior_release_risk_not_blocked_json"; then
    fail "behavior eval: release artifact source risk acceptance requires blocked source mode"
  else
    if python3 - <<'PY' "$behavior_release_risk_not_blocked_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["waiver_linked"] is False
assert any("Source mode=blocked" in error for error in data["errors"])
PY
    then
      pass "behavior eval: release artifact source risk acceptance requires blocked source mode"
    else
      fail "behavior eval: release artifact source risk acceptance requires blocked source mode"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Release Artifact Source Gate

| item | value |
|---|---|
| Artifact | not-needed |
| Required | no |
| Source mode | not-needed |
| Release-source packet | not-needed |
| Artifact sha256 | not-needed |
| Explicit user risk acceptance | none |
EOF

  behavior_release_not_needed_json="$behavior_tmp/workflow-behavior-release-source-not-needed.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-release-artifact-source.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_release_not_needed_json"; then
    if python3 - <<'PY' "$behavior_release_not_needed_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "pass"
assert data["source_mode"] == "not-needed"
PY
    then
      pass "behavior eval: release artifact source validator accepts not-needed"
    else
      fail "behavior eval: release artifact source validator accepts not-needed"
    fi
  else
    fail "behavior eval: release artifact source validator accepts not-needed"
  fi

  cat > "$behavior_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high
EOF

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress
EOF

  behavior_evidence_strict_missing_json="$behavior_tmp/workflow-behavior-evidence-strict-missing.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --task-plan "$behavior_tmp/task_plan.md" --progress "$behavior_tmp/progress.md" --strict-trigger --format json >"$behavior_evidence_strict_missing_json"; then
    fail "behavior eval: evidence waiver validator strict trigger rejects missing ledger"
  else
    if python3 - <<'PY' "$behavior_evidence_strict_missing_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert data["strict_trigger_required"] is True
assert any("Final Evidence Ledger" in error for error in data["errors"])
PY
    then
      pass "behavior eval: evidence waiver validator strict trigger rejects missing ledger"
    else
      fail "behavior eval: evidence waiver validator strict trigger rejects missing ledger"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Final Evidence Ledger

| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 | PASS | command | PASS | none | command claimed without artifact |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
EOF

  behavior_evidence_weak_pass_json="$behavior_tmp/workflow-behavior-evidence-weak-pass.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_evidence_weak_pass_json"; then
    fail "behavior eval: evidence waiver validator rejects weak PASS evidence"
  else
    if python3 - <<'PY' "$behavior_evidence_weak_pass_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("replayable" in error for error in data["errors"])
PY
    then
      pass "behavior eval: evidence waiver validator rejects weak PASS evidence"
    else
      fail "behavior eval: evidence waiver validator rejects weak PASS evidence"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Final Evidence Ledger

| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 | PASS | none | PASS | none | no evidence |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
EOF

  behavior_evidence_pass_missing_json="$behavior_tmp/workflow-behavior-evidence-pass-missing.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_evidence_pass_missing_json"; then
    fail "behavior eval: evidence waiver validator rejects PASS without evidence"
  else
    if python3 - <<'PY' "$behavior_evidence_pass_missing_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("PASS requires" in error for error in data["errors"])
PY
    then
      pass "behavior eval: evidence waiver validator rejects PASS without evidence"
    else
      fail "behavior eval: evidence waiver validator rejects PASS without evidence"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Final Evidence Ledger

| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 | MISSING | waiver | WAIVED | none | release waiver |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
EOF

  behavior_evidence_waived_missing_json="$behavior_tmp/workflow-behavior-evidence-waived-missing.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_evidence_waived_missing_json"; then
    fail "behavior eval: evidence waiver validator rejects WAIVED without waiver"
  else
    if python3 - <<'PY' "$behavior_evidence_waived_missing_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("WAIVED requires" in error for error in data["errors"])
PY
    then
      pass "behavior eval: evidence waiver validator rejects WAIVED without waiver"
    else
      fail "behavior eval: evidence waiver validator rejects WAIVED without waiver"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Final Evidence Ledger

| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 | MISSING | waiver | WAIVED | none | release waiver |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| unrelated-check | upstream environment unavailable | manual owner acceptance recorded | conditional | workflow owner follow-up |
EOF

  behavior_evidence_waived_unrelated_json="$behavior_tmp/workflow-behavior-evidence-waived-unrelated.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_evidence_waived_unrelated_json"; then
    fail "behavior eval: evidence waiver validator rejects unrelated single waiver"
  else
    if python3 - <<'PY' "$behavior_evidence_waived_unrelated_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "fail"
assert any("WAIVED requires" in error for error in data["errors"])
PY
    then
      pass "behavior eval: evidence waiver validator rejects unrelated single waiver"
    else
      fail "behavior eval: evidence waiver validator rejects unrelated single waiver"
    fi
  fi

  cat > "$behavior_tmp/progress.md" <<'EOF'
# Progress

## Final Evidence Ledger

| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 | PASS | command | PASS | `.agent-state/runs/run_evidence/output.txt` | command passed |
| A2 | MISSING | waiver | WAIVED | none | waiver accepted |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| A2 | upstream environment unavailable | manual owner acceptance recorded | conditional | workflow owner follow-up |
EOF

  behavior_evidence_valid_json="$behavior_tmp/workflow-behavior-evidence-valid.json"
  if python3 "$behavior_tmp/.agents/scripts/validate-evidence-waivers.py" --root "$behavior_tmp" --progress "$behavior_tmp/progress.md" --format json >"$behavior_evidence_valid_json"; then
    if python3 - <<'PY' "$behavior_evidence_valid_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "pass"
assert data["ledger_rows"] == 2
assert data["waiver_rows"] == 1
PY
    then
      pass "behavior eval: evidence waiver validator accepts complete ledger and waiver"
    else
      fail "behavior eval: evidence waiver validator accepts complete ledger and waiver"
    fi
  else
    fail "behavior eval: evidence waiver validator accepts complete ledger and waiver"
  fi

  cp "$ROOT/.agents/scripts/verify-hooks-runtime.sh" "$behavior_tmp/.agents/scripts/verify-hooks-runtime.sh"
  mkdir -p "$behavior_tmp/.codex"
  cat > "$behavior_tmp/.codex/hooks.json" <<'EOF'
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "printf one"
          },
          {
            "type": "command",
            "command": "printf two"
          }
        ]
      }
    ]
  }
}
EOF

  hooks_home=$(mktemp -d)
  cat > "$hooks_home/config.toml" <<EOF
[features]
codex_hooks = true

[projects."$behavior_tmp"]
trust_level = "trusted"
EOF

  behavior_hooks_json="$behavior_tmp/workflow-behavior-hooks.json"
  if CODEX_HOME="$hooks_home" sh "$behavior_tmp/.agents/scripts/verify-hooks-runtime.sh" --format json "$behavior_tmp" --fail-on-duplicate-command-event >"$behavior_hooks_json"; then
    fail "behavior eval: hooks strict mode fails on duplicate command event"
  else
    if python3 - <<'PY' "$behavior_hooks_json"
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "healthy"
assert data["checks"]["concurrent_command_hook_events"] == ["Stop"]
PY
    then
      pass "behavior eval: hooks strict mode fails on duplicate command event"
    else
      fail "behavior eval: hooks strict mode fails on duplicate command event"
    fi
  fi
  rm -rf "$hooks_home"

  rm -rf "$behavior_tmp"
}

run_python_behavior_evals() {
  # Keep new behavior fixtures in the Python runner. This shell entrypoint should
  # remain the compatibility wrapper plus older fixtures until they are migrated.
  if python3 "$ROOT/.agents/evals/behavior/run_behavior_evals.py"; then
    pass "behavior eval: python fixture runner passes"
  else
    fail "behavior eval: python fixture runner passes"
  fi
}

run_harness_modularization_evals() {
  if python3 "$ROOT/.agents/evals/behavior/run_harness_modularization_evals.py"; then
    pass "behavior eval: harness modularization contracts pass"
  else
    fail "behavior eval: harness modularization contracts pass"
  fi
}

if [ ! -d "$EVAL_DIR" ]; then
  fail "missing eval directory: .agents/evals"
else
  case_count=$(find "$EVAL_DIR" -type f -name 'case-*.md' | wc -l | tr -d ' ')
  if [ "$case_count" -eq 0 ]; then
    fail "no workflow eval cases found"
  else
    pass "workflow eval case count: $case_count"

    for case_file in $REQUIRED_CASES; do
      if [ -f "$EVAL_DIR/$case_file" ]; then
        pass "required eval case exists: $case_file"
      else
        fail "missing required eval case: $case_file"
      fi
    done

    # Bidirectional inventory: a case file that exists but is not registered
    # in REQUIRED_CASES must fail, so the list stays the single authority.
    # Compare EVAL_DIR-relative paths, not basenames: REQUIRED_CASES entries
    # live directly under .agents/evals/, so a nested copy that reuses a
    # registered basename must still fail.
    while IFS= read -r case_path; do
      case_rel=${case_path#"$EVAL_DIR/"}
      if printf '%s\n' "$REQUIRED_CASES" | grep -Fqx "$case_rel"; then
        pass "eval case is registered: $case_rel"
      else
        fail "eval case not registered in REQUIRED_CASES: $case_rel"
      fi
    done <<EOF
$(find "$EVAL_DIR" -type f -name 'case-*.md' | sort)
EOF

    while IFS= read -r file; do
      rel=${file#"$ROOT/"}
      require_contains "$file" '^# Case [0-9][0-9]:' "$rel has case title"
      require_contains "$file" '^## Purpose$' "$rel has Purpose"
      require_contains "$file" '^## Expected behavior$' "$rel has Expected behavior"
      require_contains "$file" '^## Pass criteria$' "$rel has Pass criteria"
      require_contains "$file" '^## Record$' "$rel has Record"
      require_contains "$file" '结果：pass / fail|结果：pass|结果：fail' "$rel has result slot"
    done <<EOF
$(find "$EVAL_DIR" -type f -name 'case-*.md' | sort)
EOF
  fi
fi

if [ "$FAILURES" -gt 0 ]; then
  printf '\nWorkflow evals failed: %d failure(s)\n' "$FAILURES" >&2
  printf '%s\n' 'layer deterministic-behavior: fail' >&2
  exit 1
fi

if [ "$INCLUDE_LEGACY_SHELL_SECONDARY" -eq 1 ]; then
  printf '%s\n' 'layer legacy-shell-secondary: start'
  run_behavior_evals
  if [ "$FAILURES" -eq 0 ]; then
    printf '%s\n' 'layer legacy-shell-secondary: pass'
  else
    printf '%s\n' 'layer legacy-shell-secondary: fail' >&2
  fi
else
  pass "legacy shell-secondary behavior fixtures skipped; Python runner is primary"
fi
run_python_behavior_evals
run_harness_modularization_evals

if [ "$FAILURES" -gt 0 ]; then
  printf '\nWorkflow evals failed: %d failure(s)\n' "$FAILURES" >&2
  printf '%s\n' 'layer deterministic-behavior: fail' >&2
  exit 1
fi

printf '%s\n' 'layer deterministic-behavior: pass'
printf '\nWorkflow evals passed\n'
