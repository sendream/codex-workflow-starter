#!/usr/bin/env bash

set -euo pipefail

BASE_WORKFLOW_SMOKE_MARKER="base-authoritative-smoke-20260611"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FAILURES=0
SMOKE_TMP="$(mktemp -d)"
trap 'rm -rf "$SMOKE_TMP"' EXIT
VALIDATION_LAYER="package-contract"

usage() {
  cat <<'EOF'
Usage: verify-workflow-smoke.sh [--layer package-contract]

Layers:
  package-contract  Static package, schema, syntax, and bounded contract checks.
                    This is the default after a base starter-pack change.

Run deterministic behavior separately with run-workflow-evals.sh, and use
verify-workflow-self-check.sh --all only when a source-repository aggregate is
needed. Base smoke never invokes a behavior suite.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --layer)
      shift
      if [[ $# -eq 0 ]]; then
        printf 'missing value for --layer\n' >&2
        usage >&2
        exit 2
      fi
      VALIDATION_LAYER="$1"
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

case "$VALIDATION_LAYER" in
  package-contract) ;;
  *)
    printf 'unknown validation layer: %s\n' "$VALIDATION_LAYER" >&2
    usage >&2
    exit 2
    ;;
esac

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

require_absent_file() {
  if [[ -e "$ROOT/$1" ]]; then
    fail "unexpected file exists: $1"
  else
    pass "file absent: $1"
  fi
}

require_absent_dir() {
  if [[ -d "$ROOT/$1" ]]; then
    fail "unexpected directory exists: $1"
  else
    pass "directory absent: $1"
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

require_git_or_local_exclude_contains() {
  local pattern="$1"
  local label="$2"
  local local_exclude

  local_exclude="$ROOT/.git/info/exclude"
  if grep -Eq -- "$pattern" "$ROOT/.gitignore"; then
    pass "$label"
    return
  fi

  if [[ -f "$local_exclude" ]] && grep -Eq -- "$pattern" "$local_exclude"; then
    pass "$label"
    return
  fi

  fail "$label"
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

python_syntax_check() {
  python3 - "$@" <<'PY'
import ast
import pathlib
import sys

for filename in sys.argv[1:]:
    source = pathlib.Path(filename).read_text(encoding="utf-8")
    ast.parse(source, filename=filename)
PY
}

run_package_contract() {
require_file "AGENTS.md"
require_file "code_review.md"
require_file ".gitignore"
require_file ".codex/hooks.json"
require_file ".graphifyignore"
require_file ".rgignore"
require_file ".geminiignore"
require_file ".repomixignore"
require_file ".aiderignore"
require_file ".agents/scripts/graphify-refresh.sh"
require_file ".agents/scripts/graphify-stale-check.sh"
require_file ".agents/scripts/portable.sh"
require_file ".agents/scripts/verify-workflow-smoke-fast.sh"
require_file ".agents/scripts/run-workflow-evals.sh"
require_file ".agents/scripts/validate-bootstrap.sh"
require_file ".agents/scripts/markdown_table.py"
require_file ".agents/scripts/markdown_document.py"
require_file ".agents/scripts/validator_result.py"
require_file ".agents/scripts/workflow_routing.py"
require_file ".agents/scripts/tooling-router.py"
require_file ".agents/scripts/classify-worktree-dirty.py"
require_file ".agents/scripts/validate-release-artifact-source.py"
require_file ".agents/scripts/validate-evidence-waivers.py"
require_file ".agents/scripts/validate-reviewer-assessment.py"
require_file ".agents/scripts/validate-review-authorization.py"
require_file ".agents/scripts/validate-active-task-migration.py"
require_file ".agents/scripts/validate-workflow-overlay-boundary.py"
require_file ".agents/scripts/validate-execution-loop-health.py"
require_file ".agents/scripts/validate-workflow-trace-consistency.py"
require_file ".agents/scripts/validate-dynamic-agent-campaign.py"
require_file ".agents/scripts/validate-task-closeout.py"
require_file ".agents/scripts/validate-post-commit-closeout.py"
require_file ".agents/scripts/validate-doc-fact-drift.py"
require_file ".agents/scripts/validate-task-archive-hygiene.py"
require_file ".agents/scripts/validate-run-manifest.py"
require_file ".agents/scripts/validate-workflow-evolution.py"
require_file ".agents/scripts/validate-harness-experiment.py"
require_file ".agents/scripts/harness_components.py"
require_file ".agents/scripts/run_manifest_contract.py"
require_file ".agents/scripts/validate-command-catalog.py"
require_file ".agents/scripts/validate-context-references.py"
require_file ".agents/scripts/validate-external-content-boundary.py"
require_file ".agents/scripts/context-select.py"
require_file ".agents/scripts/context_selection_contract.py"
require_file ".agents/scripts/current_task_snapshot.py"
require_file ".agents/scripts/state_compat.py"
require_file ".agents/scripts/state-compat.py"
require_file ".agents/scripts/validate-capability-card.py"
require_file ".agents/evals/behavior/test_current_task_snapshot.py"
require_file ".agents/scripts/skill-curator-report.py"
require_file ".agents/scripts/validate-skill-curator-report.py"
require_file ".agents/scripts/runtime-skill-surface-report.py"
require_file ".agents/scripts/workflow-value-report.py"
require_file ".agents/scripts/agent-state-noise-report.py"
require_file ".agents/scripts/held-out-manifest-report.py"
require_file ".agents/scripts/create-task-archive.py"
require_file ".agents/scripts/search-workflow-history.py"
if [[ -x "$ROOT/.agents/scripts/search-workflow-history.py" ]]; then
  pass "search-workflow-history.py is directly executable"
else
  fail "search-workflow-history.py is directly executable"
fi
require_file ".agents/references/harness-components.md"
require_file ".agents/references/validation-coverage-map.md"
require_file ".agents/references/workflow/gate-cards.md"
require_file ".agents/scripts/validate-local-skills.py"
require_file ".agents/scripts/sensitive-command-guard.py"
require_file ".agents/scripts/verify-hooks-runtime.sh"
require_file ".agents/scripts/capture-run-command.py"
require_file ".agents/scripts/capture-run-script.sh"
require_file ".agents/scripts/archive-legacy-runs.sh"
require_file ".agent-state/README.md"

agents_bytes="$(wc -c < "$ROOT/AGENTS.md" | tr -d ' ')"
if (( agents_bytes <= 28672 )); then
  pass "AGENTS.md byte budget stays thin (${agents_bytes} bytes)"
else
  fail "AGENTS.md exceeds 28 KiB thin-root budget (${agents_bytes} bytes); move details to references"
fi

require_contains "AGENTS.md" '本文件是复杂任务定义的唯一权威来源' "AGENTS remains project routing authority"
require_contains "AGENTS.md" '不为小任务加载三文件' "AGENTS preserves fast-path context budget"
require_contains "AGENTS.md" 'G14_STRUCTURAL_INDEX' "AGENTS indexes Structural Index gate"
require_contains "AGENTS.md" 'G16_ROLE_REVIEWER' "AGENTS indexes Role Reviewer gate"
require_contains "AGENTS.md" 'G18_RELEASE_SOURCE' "AGENTS indexes Release Source gate"
require_contains "AGENTS.md" 'Policy-Auto Reviewer' "AGENTS keeps Policy-Auto reviewer boundary"
require_contains "AGENTS.md" 'Release Artifact Source Gate' "AGENTS keeps release source trigger"
require_contains "AGENTS.md" '不自动生成图谱或代码索引' "AGENTS keeps no-auto-index structural guard"
require_not_contains "AGENTS.md" 'dirty worktree 新包必须包含 `intended-source-files\.json`' "AGENTS does not embed release packet schema details"
require_not_contains "AGENTS.md" '数量上限、typed start result、fallback、packet schema' "AGENTS does not embed reviewer packet implementation details"
require_contains ".agents/references/workflow/lifecycle-recovery.md" '^## Push / Commit / Delivery Cleanup$' "workflow details owns Push / Commit / Delivery Cleanup details"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'classify-worktree-dirty\.py' "workflow details routes dirty classifier details"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Red-team' "workflow details carries Push Gate red-team detail"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Tooling gaps' "workflow details carries release tooling gap detail"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'runtime data' "workflow details carries runtime data blocker detail"
require_contains ".agents/references/harness-components.md" 'reference-only' "harness components registry is reference-only"
require_contains ".agents/references/harness-components.md" 'not a runner' "harness components registry is not a runner"
require_contains ".agents/references/harness-components.md" 'not a state source' "harness components registry is not a state source"
require_contains ".agents/references/harness-components.md" 'not a gate' "harness components registry is not a gate"
require_contains ".agents/references/harness-components.md" 'flow-tax' "harness components registry includes flow-tax"
require_contains ".agents/references/harness-components.md" 'evidence-governance' "harness components registry includes evidence governance"
require_contains ".agents/references/harness-components.md" 'role-reviewer' "harness components registry includes role reviewer"
require_contains ".agents/references/harness-components.md" 'skill-governance' "harness components registry includes skill governance"
require_contains ".agents/references/validation-coverage-map.md" '^## Failure-mode ownership$' "validation coverage map declares ownership table"
require_contains ".agents/references/workflow/gate-cards.md" '^## Rule ownership inventory$' "Gate Cards declare rule ownership inventory"
if PYTHONPATH="$ROOT/.agents/scripts" python3 - "$ROOT/.agents/references/harness-components.md" <<'PY'
import sys
from pathlib import Path

from harness_components import validate_registry_parity

errors = validate_registry_parity(Path(sys.argv[1]))
if errors:
    for error in errors:
        print(f"fail: {error}", file=sys.stderr)
    raise SystemExit(1)
PY
then
  pass "harness component Markdown/Python IDs have complete bidirectional parity"
else
  fail "harness component Markdown/Python ID parity"
fi
require_contains ".agents/references/workflow/evolution-experiments.md" 'component_id.*assumption.*why it exists.*validation signal.*remove-or-relax when' "stale assumption register includes component attribution"
require_contains ".agents/references/workflow/verification-evidence.md" 'public benchmark.*held-out|held-out.*public benchmark' "workflow details documents public benchmark held-out boundary"
require_contains ".agents/references/validator-map.md" 'Harness component registry' "validator map indexes harness component registry"
require_absent_file "component-registry.json"
require_absent_file "workflow-state.json"
require_absent_file "change-manifest.json"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'post-submit closeout' "workflow details carries post-submit closeout detail"

require_file ".agents/evals/case-06-graphify-refresh.md"
require_file ".agents/evals/case-13-brainstorming-design-gate.md"
require_file ".agents/evals/case-14-code-review-gate.md"
require_file ".agents/evals/case-15-risk-tier-and-verification-matrix.md"
require_file ".agents/evals/case-16-tooling-map.md"
require_file ".agents/evals/case-17-stop-hook-soft-gate.md"
require_file ".agents/evals/case-18-tooling-router.md"
require_file ".agents/evals/case-19-release-hygiene.md"
require_file ".agents/evals/case-20-lightweight-handoff-collaboration.md"
require_file ".agents/evals/case-21-skill-authoring.md"
require_file ".agents/evals/case-22-path-sensitive-push-gate.md"
require_file ".agents/evals/case-23-defect-management.md"
require_file ".agents/evals/case-24-evidence-and-diff-guard.md"
require_file ".agents/evals/case-25-thin-root-routing.md"
require_file ".agents/evals/case-26-release-evidence-manifest.md"
require_file ".agents/evals/case-27-external-skill-intake.md"
require_file ".agents/evals/case-28-runtime-state-and-hooks.md"
require_file ".agents/evals/case-29-workflow-behavior-evals.md"
require_file ".agents/evals/case-30-execution-hardening.md"
require_file ".agents/evals/case-31-graphify-decision.md"
require_file ".agents/evals/case-32-legacy-runs-hygiene.md"
require_file ".agents/evals/case-33-cold-start-knowledge-ingestion.md"
require_file ".agents/evals/case-35-isolated-reviewer.md"
require_file ".agents/evals/case-36-local-skill-promotion.md"
require_file ".agents/evals/case-37-release-artifact-source-gate.md"
require_file ".agents/evals/case-42-active-task-migration.md"
require_file ".agents/evals/case-43-workflow-overlay-boundary.md"
require_file ".agents/evals/case-44-execution-loop-health.md"
require_file ".agents/evals/case-45-hermes-inspired-hardening.md"
require_file ".agents/evals/case-46-review-to-implementation-boundary.md"
require_file ".agents/evals/case-47-multi-agent-role-assessment.md"
require_file ".agents/evals/case-48-workflow-trace-consistency.md"
require_file ".agents/evals/case-49-dynamic-agent-campaign.md"
require_file ".agents/evals/case-50-archive-memory-layer.md"
require_file ".agents/evals/case-52-task-closeout-gate.md"
require_file ".agents/evals/case-53-context-reference-safety.md"
require_file ".agents/evals/case-54-external-content-boundary.md"
require_file ".agents/evals/case-55-eval-taxonomy-and-stale-assumptions.md"
require_file ".agents/evals/case-56-requirement-reconciliation.md"
require_file ".agents/evals/case-57-source-roots-and-typed-evidence.md"
require_file ".agents/evals/case-59-external-eval-advisory.md"
require_file ".agents/evals/case-60-harness-component-registry.md"
require_file ".agents/evals/case-61-held-out-manifest-boundary.md"
require_file ".agents/evals/case-62-workflow-evolution-chain.md"
require_file ".agents/evals/case-63-harness-evolution-acceptance.md"
require_file ".agents/evals/held-out/held-out-manifest.example.json"
require_file ".agents/evals/behavior/run_harness_modularization_evals.py"
require_file ".agents/evals/trajectory/case-release-external-system.json"
require_file ".agents/evals/trajectory/case-review-only-no-write.json"
require_file ".agents/evals/trajectory/case-policy-auto-invalid-packet.json"
require_file ".agents/evals/trajectory/case-graphify-no-auto-refresh.json"
require_file ".agents/evals/trajectory/case-dynamic-agent-campaign.json"
require_file ".agents/references/common-pitfalls.md"
require_file ".agents/references/project-conventions.md"
require_file ".agents/references/tooling-map.md"
require_file ".agents/references/validator-map.md"
require_file ".agents/references/workflow-details.md"
require_file ".agents/references/workflow/routing-planning.md"
require_file ".agents/references/workflow/context-memory.md"
require_file ".agents/references/workflow/reviewer-governance.md"
require_file ".agents/references/workflow/verification-evidence.md"
require_file ".agents/references/workflow/lifecycle-recovery.md"
require_file ".agents/references/workflow/tooling-safety.md"
require_file ".agents/references/workflow/evolution-experiments.md"
require_file ".agents/references/command-catalog.md"
require_file ".agents/references/terminology.md"
require_file ".agents/tasks/README.md"
require_file ".agents/runs/README.md"
require_file ".agents/runs/.gitignore"
require_file ".agents/skills/planning-with-files/SKILL.md"
require_file ".agents/templates/project-readme.md"
require_file ".agents/templates/task_plan.core.md"
require_file ".agents/templates/findings.core.md"
require_file ".agents/templates/progress.core.md"
require_file ".agents/templates/multi-agent-campaign.md"
require_file ".agents/templates/campaign-manifest.json"
require_file ".agents/templates/campaign-metrics.json"
require_file ".agents/templates/command-contract.md"
require_file ".agents/templates/task_archive.md"
require_file ".agents/templates/capability-card.md"
require_file ".agents/templates/appendices/progress.bounded-next-step-appendix.md"
require_file ".agents/templates/appendices/task_plan.behavior-appendix.md"
require_file ".agents/templates/appendices/progress.release-appendix.md"
require_file ".agents/templates/appendices/progress.reviewer-appendix.md"
require_file ".agents/templates/appendices/progress.human-decision-appendix.md"
require_file ".agents/templates/appendices/workflow-source-change-attribution.md"
require_file ".agents/templates/appendices/findings.knowledge-environment-appendix.md"
require_contains ".agents/templates/task_plan.core.md" 'Appendix Triggers' "task plan core template points to triggered appendices"
require_contains ".agents/templates/progress.core.md" 'Appendix Triggers' "progress core template points to triggered appendices"
require_contains ".agents/templates/findings.core.md" 'Appendix Triggers' "findings core template points to triggered appendices"
require_contains ".agents/templates/progress.core.md" 'progress\.bounded-next-step-appendix\.md' "progress core template points to bounded next-step appendix"
require_contains ".agents/templates/progress.core.md" 'progress\.human-decision-appendix\.md' "progress core template points to human decision appendix"
require_contains ".agents/templates/appendices/progress.bounded-next-step-appendix.md" 'not task state' "bounded next-step appendix is not task state"
require_contains ".agents/templates/appendices/progress.bounded-next-step-appendix.md" 'not a runner' "bounded next-step appendix is not a runner"
require_contains ".agents/templates/appendices/progress.human-decision-appendix.md" 'not a second state source' "human decision appendix is not a state source"
require_contains ".agents/templates/appendices/workflow-source-change-attribution.md" 'Optional appendix for workflow-source changes only' "workflow-source attribution appendix is optional"
require_contains ".agents/templates/appendices/workflow-source-change-attribution.md" 'not a runner' "workflow-source attribution appendix is not a runner"
require_contains ".agents/templates/appendices/workflow-source-change-attribution.md" 'reward_hacking_review' "workflow-source attribution appendix includes reward-hacking review field"
require_contains ".agents/templates/appendices/progress.release-appendix.md" 'not task state' "progress release appendix is not a state source"
require_contains ".agents/templates/appendices/progress.release-appendix.md" 'allowed-diff-build' "progress release appendix includes current allowed-diff source mode"
require_not_contains ".agents/templates/appendices/progress.release-appendix.md" 'risk-accepted' "progress release appendix avoids legacy risk-accepted dirty disposition"
require_contains ".agents/templates/appendices/progress.release-appendix.md" 'Explicit user risk acceptance.*none / required / accepted' "progress release appendix uses validator-compatible risk acceptance values"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'not task state' "progress reviewer appendix is not a state source"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'Reviewer Start Authority' "progress reviewer appendix includes reviewer start authority"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'explicit-denied' "progress reviewer appendix includes explicit-denied start result"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'revoked' "progress reviewer appendix includes revoked authorization scope"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'not-retained-after-submission' "progress reviewer appendix defines submitted packet compaction"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'Durable review summary' "progress reviewer appendix requires durable submitted review summary"
require_contains ".agents/templates/appendices/progress.reviewer-appendix.md" 'focus.*verdict.*disposition.*unresolved risk' "progress reviewer appendix summary uses disposition column"
require_contains ".agents/templates/appendices/progress.evidence-waiver-appendix.md" 'MANUAL' "evidence waiver appendix includes manual final evidence status"
require_contains ".agents/templates/appendices/progress.evidence-waiver-appendix.md" 'NOT_APPLICABLE' "evidence waiver appendix includes not-applicable final evidence status"
require_not_contains ".agents/templates/appendices/progress.evidence-waiver-appendix.md" 'normal / negative' "evidence waiver appendix uses current case class taxonomy"
require_contains ".agents/templates/appendices/task_plan.behavior-appendix.md" 'A\. 推荐.*\(Recommended\).*B\.' "behavior appendix puts recommended clarification option first"
require_contains ".agents/templates/appendices/task_plan.behavior-appendix.md" 'permission-deny' "behavior appendix includes current permission-deny case class"
require_not_contains ".agents/templates/appendices/task_plan.behavior-appendix.md" 'normal / negative' "behavior appendix avoids legacy case class taxonomy"
require_contains ".agents/templates/appendices/task_plan.risk-release-appendix.md" 'source mode candidate.*allowed-diff-build' "risk/release planning appendix includes allowed-diff source mode"
require_not_contains ".agents/templates/appendices/task_plan.risk-release-appendix.md" '\| role \| trigger \| packet \| verdict \| main disposition \|' "risk/release planning appendix does not use legacy reviewer disposition table"
require_contains ".agents/templates/appendices/findings.knowledge-environment-appendix.md" 'not task state' "findings knowledge appendix is not a state source"
require_contains ".agents/evals/optional/p2-tool-surface-budget-report.md" '^# P2:' "optional tool surface report is not numbered like a default eval case"
require_contains ".agents/evals/optional/p2-harness-benchmark-suite.md" '^# P2:' "optional benchmark suite is not numbered like a default eval case"
require_contains ".agents/evals/optional/p2-live-eval-experiment-profile.md" '^# P2:' "optional live eval profile is not numbered like a default eval case"
require_contains ".agents/evals/case-61-held-out-manifest-boundary.md" 'metadata-only' "case 61 documents metadata-only held-out boundary"
require_contains ".agents/evals/held-out/held-out-manifest.example.json" '"type": "held-out-eval-manifest"' "held-out example has manifest type"
require_contains ".agents/evals/held-out/held-out-manifest.example.json" '"stores_answers": false' "held-out example does not store answers"
require_contains ".agents/evals/held-out/held-out-manifest.example.json" '"answer_storage": "not-stored"' "held-out example declares no answer storage"
require_contains ".agents/scripts/held-out-manifest-report.py" 'samples_read' "held-out report declares sample read boundary"
require_contains ".agents/scripts/held-out-manifest-report.py" 'answers_read' "held-out report declares answer read boundary"
require_contains ".agents/scripts/held-out-manifest-report.py" 'public/advisory benchmark' "held-out report rejects public/advisory benchmark substitution"
require_contains ".agents/references/validator-map.md" 'Bounded Next-Step Loop contract' "validator map indexes bounded next-step loop contract"
require_contains ".agents/references/validator-map.md" 'bounded-next-step-only' "validator map points to focused bounded next-step check"
require_contains ".agents/references/validator-map.md" 'does not create a runner' "bounded next-step validator map row does not create runner"
require_contains ".agents/templates/task_archive.md" 'Recall Metadata \(Optional\)' "task archive template supports optional recall metadata"
require_contains ".agents/templates/task_archive.md" 'event.*entities.*source_refs|source_refs.*entities.*event' "task archive template documents event/entities/source_refs"
require_contains ".agents/scripts/search-workflow-history.py" 'FIELD_WEIGHTS' "history search uses field-weighted lexical ranking"
require_contains ".agents/scripts/search-workflow-history.py" 'query_trace' "history search emits query trace"
require_contains ".agents/evals/case-50-archive-memory-layer.md" 'source_refs.*metadata only|metadata only.*source_refs' "case-50 keeps source_refs metadata-only"
require_contains ".agents/templates/progress.md" 'Requirement Reconciliation' "progress template includes requirement reconciliation"
require_contains ".agents/templates/progress.md" 'Source Roots / Repos Touched' "progress template includes source roots touched"
require_contains ".agents/templates/progress.md" 'source_confidence' "progress template records structural index source confidence"
require_contains ".agents/templates/progress.md" 'Active slice id' "progress template records active slice id"
require_contains ".agents/templates/progress.md" 'Rollover state' "progress template records rollover state"
require_contains ".agents/templates/task_plan.md" 'Affected Source Roots' "task plan template includes affected source roots"
require_contains ".agents/templates/task_plan.md" 'Structural Index Query Plan' "task plan uses structural index query plan, not duplicate evidence"
require_contains ".agents/references/project-conventions.md" 'Source Root Registry' "project conventions define source root registry"
require_contains ".agents/references/project-conventions.md" 'per-root freshness|freshness is per-root|freshness 是 per-root' "project conventions define per-root index freshness"
require_contains ".agents/references/workflow/tooling-safety.md" 'source_confidence=source-confirmed / test-confirmed' "workflow details define source confidence confidence ladder"
require_contains ".agents/scripts/validate-task-closeout.py" 'Source Roots / Repos Touched' "task closeout validates source roots touched"
require_contains ".agents/scripts/validate-task-closeout.py" 'git-commit-' "task closeout distinguishes git commit refs from run ids"
require_contains ".agents/scripts/validate-task-closeout.py" 'bounded-next-step-only' "task closeout exposes focused bounded next-step mode"
require_contains ".agents/scripts/validate-task-closeout.py" 'Skill Curator Closeout' "task closeout surfaces skill curator human-needed decisions"
require_contains ".agents/scripts/validate-task-closeout.py" 'Human Decision Surface' "task closeout surfaces workflow value human decisions"
require_contains ".agents/templates/appendices/progress.human-decision-appendix.md" 'Skill Curator Closeout' "human decision appendix points dedicated skill decisions to skill curator closeout"
require_not_contains ".agents/templates/appendices/progress.human-decision-appendix.md" 'workflow-value-report / skill-curator' "human decision appendix does not duplicate skill curator closeout source"
require_contains ".agents/scripts/validate-skill-curator-report.py" 'plugin/MCP/hook' "skill curator validator treats plugin/MCP/hook capability as human-needed"
require_contains ".agents/references/validator-map.md" 'Runtime skill/plugin surface report' "validator map indexes runtime skill/plugin surface report"
require_contains ".agents/references/validator-map.md" 'does not install, enable, update, remove' "runtime skill/plugin surface report remains report-only"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'historical-packet' "release source validator supports historical packet scope"
require_contains ".agents/evals/case-57-source-roots-and-typed-evidence.md" 'source-file:<root_id>:<path>' "case-57 covers typed source-file evidence refs"
require_contains ".agents/templates/task_plan.md" 'test oracle / independence' "task plan template records test oracle independence"
require_contains ".agents/scripts/validate-traceability.py" 'Requirement Reconciliation' "traceability validator checks requirement reconciliation conflicts"
require_contains ".agents/scripts/validate-traceability.py" 'requires linked acceptance_id or scenario_id' "traceability validator rejects unlinked blocking reconciliation rows"
require_contains ".agents/scripts/validate-traceability.py" 'unknown linked acceptance_id' "traceability validator rejects unknown reconciliation acceptance links"
require_contains ".agents/scripts/validate-traceability.py" 'unknown linked scenario_id' "traceability validator rejects unknown reconciliation scenario links"
require_contains ".agents/scripts/validate-traceability.py" 'test oracle / independence remains' "traceability validator rejects unresolved test oracle PASS rows"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'needs-human-check with PASS ledger' "behavior eval covers needs-human-check reconciliation conflict"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'partially unknown reconciliation acceptance link' "behavior eval covers partially unknown reconciliation acceptance link"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'partially unknown reconciliation scenario link' "behavior eval covers partially unknown reconciliation scenario link"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'focused BNSL mode accepts valid guided-loop contract' "behavior eval covers focused BNSL positive case"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'focused BNSL mode rejects missing stop conditions' "behavior eval covers focused BNSL negative case"
require_contains ".agents/scripts/run-workflow-evals.sh" 'case-56-requirement-reconciliation.md' "workflow eval required cases include requirement reconciliation"
require_not_contains ".agents/templates/task_plan.md" 'git-slice-ledger|Git slice ledger' "task plan template avoids undefined git-slice-ledger state source"
require_not_contains ".agents/references/workflow-details.md" 'git-slice-ledger|Git slice ledger' "workflow details avoids undefined git-slice-ledger state source"
require_absent_file "agent-debug-packet.json"
require_absent_file "agent-debug-packet.md"
require_absent_dir "agent-debug-packet"
require_absent_file "agent-view-debug.json"
require_absent_file "agent-view-debug.md"
require_absent_dir "agent-view-debug"
require_absent_file "agent-view-debug-packet.json"
require_absent_file "agent-view-debug-packet.md"
require_absent_dir "agent-view-debug-packet"
require_absent_file "debug-packet.json"
require_absent_file "debug-packet.md"
require_absent_dir "debug-packet"
require_absent_file "memory.md"
require_absent_file "workflow-debug.json"
require_absent_file "workflow-debug.md"
require_absent_dir "workflow-debug"
require_absent_file "workflow-trace.json"
require_absent_file "workflow-plan.json"
require_absent_file "workflow-run.json"
require_absent_file "workflow_trace.json"
require_absent_file "archive-index.json"

agents_lines=$(wc -l < "$ROOT/AGENTS.md" | tr -d ' ')
if [[ "$agents_lines" -le 250 ]]; then
  pass "project AGENTS stays within thin-root line budget: $agents_lines"
else
  fail "project AGENTS exceeds thin-root line budget: $agents_lines"
fi

if command -v python3 >/dev/null 2>&1; then
  if python3 -m json.tool "$ROOT/.codex/hooks.json" >/dev/null; then
    pass ".codex/hooks.json is valid JSON"
  else
    fail ".codex/hooks.json is invalid JSON"
  fi
else
  fail "python3 is required to validate hooks JSON"
fi

if bash -n "$ROOT/.agents/scripts/graphify-refresh.sh"; then
  pass "graphify-refresh.sh syntax"
else
  fail "graphify-refresh.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/graphify-stale-check.sh"; then
  pass "graphify-stale-check.sh syntax"
else
  fail "graphify-stale-check.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/portable.sh"; then
  pass "portable.sh syntax"
else
  fail "portable.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/run-workflow-evals.sh"; then
  pass "run-workflow-evals.sh syntax"
else
  fail "run-workflow-evals.sh syntax"
fi

if bash -n "$ROOT/.agents/scripts/verify-workflow-smoke-fast.sh"; then
  pass "verify-workflow-smoke-fast.sh syntax"
else
  fail "verify-workflow-smoke-fast.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/validate-bootstrap.sh"; then
  pass "validate-bootstrap.sh syntax"
else
  fail "validate-bootstrap.sh syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/tooling-router.py"; then
  pass "tooling-router.py syntax"
else
  fail "tooling-router.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/markdown_table.py"; then
  pass "markdown_table.py syntax"
else
  fail "markdown_table.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/markdown_document.py"; then
  pass "markdown_document.py syntax"
else
  fail "markdown_document.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validator_result.py"; then
  pass "validator_result.py syntax"
else
  fail "validator_result.py syntax"
fi

if python3 - "$ROOT/.agents/scripts" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import markdown_table as md
import workflow_routing as wr

row = md.split_markdown_table_row(r"| a\|b | `grep a|b` | ok |")
assert row == ["a|b", "grep a|b", "ok"], row
tables = md.parse_markdown_tables("""| A | B |\n|---|---|\n| one\\|two | `x|y` |\n""", strict=True)
assert tables[0].rows[0] == ["one|two", "x|y"], tables[0].rows
legacy_routing = """## Workflow Routing
| field | value |
| Risk Tier | high |
| Impact Scope | external-system |
"""
assert wr.extract_risk_tier(legacy_routing) == "high"
assert wr.extract_impact_scope(legacy_routing) == "external-system"
try:
    md.parse_markdown_tables("| A | B |\n|---|---|\n| only-one |\n", strict=True)
except md.MarkdownTableError:
    pass
else:
    raise AssertionError("strict parser accepted mismatched columns")
PY
then
  pass "markdown_table.py handles escaped/code pipes and strict column errors"
else
  fail "markdown_table.py handles escaped/code pipes and strict column errors"
fi

if python_syntax_check "$ROOT/.agents/scripts/classify-worktree-dirty.py"; then
  pass "classify-worktree-dirty.py syntax"
else
  fail "classify-worktree-dirty.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/workflow_routing.py"; then
  pass "workflow_routing.py syntax"
else
  fail "workflow_routing.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/context-select.py"; then
  pass "context-select.py syntax"
else
  fail "context-select.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/context_selection_contract.py"; then
  pass "context_selection_contract.py syntax"
else
  fail "context_selection_contract.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/current_task_snapshot.py"; then
  pass "current_task_snapshot.py syntax"
else
  fail "current_task_snapshot.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/state_compat.py" "$ROOT/.agents/scripts/state-compat.py" "$ROOT/.agents/scripts/validate-capability-card.py"; then
  pass "state compatibility and capability-card validator syntax"
else
  fail "state compatibility and capability-card validator syntax"
fi

if python3 "$ROOT/.agents/evals/behavior/test_current_task_snapshot.py" >$SMOKE_TMP/current-task-snapshot.out 2>&1; then
  pass "current task snapshot contract tests"
else
  fail "current task snapshot contract tests"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-release-artifact-source.py"; then
  pass "validate-release-artifact-source.py syntax"
else
  fail "validate-release-artifact-source.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-evidence-waivers.py"; then
  pass "validate-evidence-waivers.py syntax"
else
  fail "validate-evidence-waivers.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-reviewer-assessment.py"; then
  pass "validate-reviewer-assessment.py syntax"
else
  fail "validate-reviewer-assessment.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-review-authorization.py"; then
  pass "validate-review-authorization.py syntax"
else
  fail "validate-review-authorization.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-active-task-migration.py"; then
  pass "validate-active-task-migration.py syntax"
else
  fail "validate-active-task-migration.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-workflow-overlay-boundary.py"; then
  pass "validate-workflow-overlay-boundary.py syntax"
else
  fail "validate-workflow-overlay-boundary.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-execution-loop-health.py"; then
  pass "validate-execution-loop-health.py syntax"
else
  fail "validate-execution-loop-health.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-workflow-trace-consistency.py"; then
  pass "validate-workflow-trace-consistency.py syntax"
else
  fail "validate-workflow-trace-consistency.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-dynamic-agent-campaign.py"; then
  pass "validate-dynamic-agent-campaign.py syntax"
else
  fail "validate-dynamic-agent-campaign.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-task-closeout.py"; then
  pass "validate-task-closeout.py syntax"
else
  fail "validate-task-closeout.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-post-commit-closeout.py"; then
  pass "validate-post-commit-closeout.py syntax"
else
  fail "validate-post-commit-closeout.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-doc-fact-drift.py"; then
  pass "validate-doc-fact-drift.py syntax"
else
  fail "validate-doc-fact-drift.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-task-archive-hygiene.py"; then
  pass "validate-task-archive-hygiene.py syntax"
else
  fail "validate-task-archive-hygiene.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/create-task-archive.py"; then
  pass "create-task-archive.py syntax"
else
  fail "create-task-archive.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-run-manifest.py"; then
  pass "validate-run-manifest.py syntax"
else
  fail "validate-run-manifest.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-workflow-evolution.py"; then
  pass "validate-workflow-evolution.py syntax"
else
  fail "validate-workflow-evolution.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-harness-experiment.py"; then
  pass "validate-harness-experiment.py syntax"
else
  fail "validate-harness-experiment.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/harness_components.py" && python_syntax_check "$ROOT/.agents/scripts/run_manifest_contract.py"; then
  pass "harness component and run manifest contracts syntax"
else
  fail "harness component and run manifest contracts syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-command-catalog.py"; then
  pass "validate-command-catalog.py syntax"
else
  fail "validate-command-catalog.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-context-references.py"; then
  pass "validate-context-references.py syntax"
else
  fail "validate-context-references.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-external-content-boundary.py"; then
  pass "validate-external-content-boundary.py syntax"
else
  fail "validate-external-content-boundary.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/skill-curator-report.py"; then
  pass "skill-curator-report.py syntax"
else
  fail "skill-curator-report.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-skill-curator-report.py"; then
  pass "validate-skill-curator-report.py syntax"
else
  fail "validate-skill-curator-report.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/runtime-skill-surface-report.py"; then
  pass "runtime-skill-surface-report.py syntax"
else
  fail "runtime-skill-surface-report.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/workflow-value-report.py"; then
  pass "workflow-value-report.py syntax"
else
  fail "workflow-value-report.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/agent-state-noise-report.py"; then
  pass "agent-state-noise-report.py syntax"
else
  fail "agent-state-noise-report.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/held-out-manifest-report.py"; then
  pass "held-out-manifest-report.py syntax"
else
  fail "held-out-manifest-report.py syntax"
fi

if [[ -x "$ROOT/.agents/scripts/runtime-skill-surface-report.py" ]]; then
  pass "runtime-skill-surface-report.py is directly executable"
else
  fail "runtime-skill-surface-report.py is directly executable"
fi

if [[ -x "$ROOT/.agents/scripts/workflow-value-report.py" ]]; then
  pass "workflow-value-report.py is directly executable"
else
  fail "workflow-value-report.py is directly executable"
fi

if [[ -x "$ROOT/.agents/scripts/agent-state-noise-report.py" ]]; then
  pass "agent-state-noise-report.py is directly executable"
else
  fail "agent-state-noise-report.py is directly executable"
fi

if [[ -x "$ROOT/.agents/scripts/held-out-manifest-report.py" ]]; then
  pass "held-out-manifest-report.py is directly executable"
else
  fail "held-out-manifest-report.py is directly executable"
fi

if [[ -x "$ROOT/.agents/scripts/validate-harness-experiment.py" ]]; then
  pass "validate-harness-experiment.py is directly executable"
else
  fail "validate-harness-experiment.py is directly executable"
fi

if [[ -x "$ROOT/.agents/scripts/create-task-archive.py" ]]; then
  pass "create-task-archive.py is directly executable"
else
  fail "create-task-archive.py is directly executable"
fi

mkdir -p "$SMOKE_TMP/codex-home"
if "$ROOT/.agents/scripts/runtime-skill-surface-report.py" \
  --root "$ROOT" \
  --codex-home "$SMOKE_TMP/codex-home" \
  --format json \
  | python3 -m json.tool >/dev/null; then
  pass "runtime-skill-surface-report.py emits valid JSON"
else
  fail "runtime-skill-surface-report.py emits valid JSON"
fi

WORKFLOW_VALUE_FIXTURE="$SMOKE_TMP/workflow-value-report-fixture"
mkdir -p "$WORKFLOW_VALUE_FIXTURE"
cat >"$WORKFLOW_VALUE_FIXTURE/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier: standard
EOF
cat >"$WORKFLOW_VALUE_FIXTURE/progress.md" <<'EOF'
# Progress

## Workflow Trace
| step | status | evidence |
|---|---|---|
| task_closeout | focused | progress.md |
EOF
cat >"$WORKFLOW_VALUE_FIXTURE/findings.md" <<'EOF'
# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | workflow_synced_at | applies_from | source_baseline | candidate type | eval guard | disposition |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| not-needed | none | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed |
EOF

if "$ROOT/.agents/scripts/workflow-value-report.py" \
  --root "$WORKFLOW_VALUE_FIXTURE" \
  --format json \
  | python3 -m json.tool >/dev/null; then
  pass "workflow-value-report.py emits valid JSON"
else
  fail "workflow-value-report.py emits valid JSON"
fi

AGENT_STATE_NOISE_FIXTURE="$SMOKE_TMP/agent-state-noise-fixture"
mkdir -p "$AGENT_STATE_NOISE_FIXTURE/.agent-state/runs/r1" "$AGENT_STATE_NOISE_FIXTURE/.agent-state/runs/r2" "$AGENT_STATE_NOISE_FIXTURE/.agent-state/backups/b1"
cat >"$AGENT_STATE_NOISE_FIXTURE/.agent-state/runs/r1/manifest.json" <<'EOF'
{"schema_version":1,"status":"pass"}
EOF
printf 'large-ish artifact\n' >"$AGENT_STATE_NOISE_FIXTURE/.agent-state/runs/r2/output.log"
AGENT_STATE_NOISE_JSON="$SMOKE_TMP/agent-state-noise.json"
if "$ROOT/.agents/scripts/agent-state-noise-report.py" \
  --root "$AGENT_STATE_NOISE_FIXTURE" \
  --format json >"$AGENT_STATE_NOISE_JSON" \
  && python3 - "$AGENT_STATE_NOISE_JSON" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    payload = json.load(handle)
assert payload["report_only"] is True
assert payload["state_source"] is False
assert payload["runner"] is False
assert payload["writes_default"] is False
assert payload["cleanup_executed"] is False
assert payload["agent_state"]["present"] is True
assert payload["runs"]["run_count"] == 2
assert payload["runs"]["missing_manifest_count"] == 1
assert payload["recommendations"]
PY
then
  pass "agent-state-noise-report.py emits report-only JSON"
else
  fail "agent-state-noise-report.py emits report-only JSON"
fi

if "$ROOT/.agents/scripts/held-out-manifest-report.py" \
  --root "$ROOT" \
  --manifest ".agents/evals/held-out/held-out-manifest.example.json" \
  --format json \
  | python3 -m json.tool >/dev/null; then
  pass "held-out-manifest-report.py emits valid JSON"
else
  fail "held-out-manifest-report.py emits valid JSON"
fi

ARCHIVE_HELPER_FIXTURE="$SMOKE_TMP/archive-helper-fixture"
mkdir -p "$ARCHIVE_HELPER_FIXTURE/.agent-state/runs/r1"
cat >"$ARCHIVE_HELPER_FIXTURE/task_plan.md" <<'EOF'
# Task Plan

## Workflow Routing
| field | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | visible |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|---|---|
| A1 | not-needed | workflow | artifact | archive helper smoke | independent-fixture | none | none | block | .agent-state/runs/r1/manifest.json |
EOF
cat >"$ARCHIVE_HELPER_FIXTURE/findings.md" <<'EOF'
# Findings

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `README.md` | none | not-needed | not-needed | not-needed | not-needed | no durable knowledge |
EOF
cat >"$ARCHIVE_HELPER_FIXTURE/progress.md" <<'EOF'
# Progress

## Current Status
| item | value |
|---|---|
| summary | archive helper smoke fixture |
| Next Action | none |
EOF
echo '{"schema_version":1,"run_id":"r1","status":"pass","summary":"smoke"}' >"$ARCHIVE_HELPER_FIXTURE/.agent-state/runs/r1/manifest.json"

if "$ROOT/.agents/scripts/create-task-archive.py" \
  --root "$ARCHIVE_HELPER_FIXTURE" \
  --task-id 20260629-smoke-archive \
  --completed-at 2026-06-29 \
  --dry-run \
  --format json \
  | python3 -m json.tool >/dev/null \
  && [[ ! -e "$ARCHIVE_HELPER_FIXTURE/.agents/tasks/20260629-smoke-archive" ]]; then
  pass "create-task-archive.py emits valid dry-run JSON without writing archive"
else
  fail "create-task-archive.py emits valid dry-run JSON without writing archive"
fi

if python_syntax_check "$ROOT/.agents/scripts/search-workflow-history.py"; then
  pass "search-workflow-history.py syntax"
else
  fail "search-workflow-history.py syntax"
fi

if python_syntax_check "$ROOT/.agents/scripts/validate-local-skills.py"; then
  pass "validate-local-skills.py syntax"
else
  fail "validate-local-skills.py syntax"
fi

if python3 "$ROOT/.agents/scripts/validate-local-skills.py" --root "$ROOT" --strict-quality >$SMOKE_TMP/validate-local-skills-strict.out 2>&1; then
  pass "repo-local skills satisfy strict workflow metadata contract"
else
  fail "repo-local skills satisfy strict workflow metadata contract"
fi

if python_syntax_check "$ROOT/.agents/scripts/sensitive-command-guard.py"; then
  pass "sensitive-command-guard.py syntax"
else
  fail "sensitive-command-guard.py syntax"
fi

if sh -n "$ROOT/.agents/scripts/verify-hooks-runtime.sh"; then
  pass "verify-hooks-runtime.sh syntax"
else
  fail "verify-hooks-runtime.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/capture-run-script.sh"; then
  pass "capture-run-script.sh syntax"
else
  fail "capture-run-script.sh syntax"
fi

if sh -n "$ROOT/.agents/scripts/archive-legacy-runs.sh"; then
  pass "archive-legacy-runs.sh syntax"
else
  fail "archive-legacy-runs.sh syntax"
fi

hooks_runtime_tmp=$(mktemp -d)
mkdir -p "$hooks_runtime_tmp"
cat > "$hooks_runtime_tmp/config.toml" <<EOF
[features]
codex_hooks = true

[projects."$ROOT"]
trust_level = "trusted"
EOF

if CODEX_HOME="$hooks_runtime_tmp" "$ROOT/.agents/scripts/verify-hooks-runtime.sh" --format json "$ROOT" >$SMOKE_TMP/hooks-runtime-smoke.json; then
  if python3 - <<'PY' $SMOKE_TMP/hooks-runtime-smoke.json
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["status"] == "healthy", data
assert data["checks"]["project_trust"] == "trusted", data
assert data["checks"]["codex_hooks_feature_flag"] == "enabled", data
PY
  then
    pass "hooks runtime self-check recognizes trusted project"
  else
    fail "hooks runtime self-check recognizes trusted project"
  fi
else
  fail "hooks runtime self-check recognizes trusted project"
fi

}

run_legacy_secondary_behavior_smoke() {
if python3 "$ROOT/.agents/scripts/classify-worktree-dirty.py" --root "$ROOT" --format json >$SMOKE_TMP/classify-worktree-dirty.json; then
  if python3 -m json.tool $SMOKE_TMP/classify-worktree-dirty.json >/dev/null 2>&1; then
    pass "dirty classifier emits valid JSON"
  else
    fail "dirty classifier emits valid JSON"
  fi
else
  fail "dirty classifier runs"
fi

if python3 "$ROOT/.agents/scripts/classify-worktree-dirty.py" --root "$ROOT" --summary >$SMOKE_TMP/classify-worktree-dirty-summary.txt; then
  if grep -Eq 'context summary:|runtime-or-sensitive|generated-or-structural-index|generated-or-graphify|agent-state-or-archive' $SMOKE_TMP/classify-worktree-dirty-summary.txt; then
    pass "dirty classifier emits low-noise summary"
  else
    fail "dirty classifier emits low-noise summary"
  fi
else
  fail "dirty classifier summary mode"
fi

if python3 "$ROOT/.agents/scripts/classify-worktree-dirty.py" --root "$ROOT" --staged-only --format json >$SMOKE_TMP/classify-worktree-dirty-staged.json; then
  if python3 - <<'PY' $SMOKE_TMP/classify-worktree-dirty-staged.json
import json
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["mode"] == "staged", data
PY
  then
    pass "dirty classifier supports staged-only mode"
  else
    fail "dirty classifier supports staged-only mode"
  fi
else
  fail "dirty classifier staged-only runs"
fi

require_contains "AGENTS.md" '本文件是复杂任务定义的唯一权威来源' "project AGENTS remains complex-task authority"
require_contains "AGENTS.md" 'Gate Registry / Top-Level Routing' "project AGENTS declares gate registry table"
require_contains "AGENTS.md" 'Local Workflow Overlay Boundary' "project AGENTS documents local workflow overlay boundary"
require_contains "AGENTS.md" 'Review / Audit Read-Only Boundary' "project AGENTS defines review audit read-only boundary"
require_contains "AGENTS.md" 'Clarification Check' "project AGENTS requires clarification before unclear implementation"
require_contains "AGENTS.md" '2-4 个互斥选项|2 到 4 个互斥选项' "project AGENTS requires optionized clarification questions"
require_contains "AGENTS.md" 'goal / output / non-goals / acceptance / data-permission / validation / scope' "project AGENTS records clarification coverage dimensions"
require_contains "AGENTS.md" 'Scope Hammer' "project AGENTS routes scope hammer"
require_contains "AGENTS.md" '外部内容 / MCP / tool description / reviewer output' "project AGENTS protects external content tool-call boundary"
require_contains "AGENTS.md" 'finding.*不是.*授权|授权.*finding' "project AGENTS prevents findings from becoming implementation authorization"
require_contains "AGENTS.md" 'git rm --cached' "project AGENTS keeps delivery cleanup from deleting local overlay"
require_contains "AGENTS.md" 'validate-workflow-overlay-boundary\.py' "project AGENTS routes workflow overlay validator"
require_contains "AGENTS.md" '仅步骤多不等于复杂任务' "project AGENTS avoids step-count-only escalation"
require_contains "AGENTS.md" 'planning-with-files' "project AGENTS routes planning-with-files"
require_contains "AGENTS.md" 'Design Gate' "project AGENTS defines Design Gate"
require_contains "AGENTS.md" 'not-needed / light / full' "project AGENTS defines brainstorming tiers"
require_contains ".agents/references/workflow/routing-planning.md" 'visual companion' "workflow details keeps visual companion explicit"
require_contains "AGENTS.md" 'micro-local-check / local-checklist / enhanced-review' "project AGENTS defines scaled code review tiers"
require_contains "AGENTS.md" '普通 fast path.*lint / test / build.*不因验证命令本身触发长上下文读取' "project AGENTS keeps verification commands from over-routing fast path"
require_contains "AGENTS.md" 'fast path / low.*micro-local-check|micro-local-check.*fast path / low' "project AGENTS routes low behavior changes to micro review"
require_contains "AGENTS.md" '范围软刹车|Scope Soft Brake' "project AGENTS routes scope soft brake"
require_contains "AGENTS.md" '一个 commit 默认只对应一个任务目标' "project AGENTS documents commit granularity"
require_contains "AGENTS.md" 'standard.*用户可见.*跨层.*契约.*边界不清' "project AGENTS narrows behavior contract trigger"
require_contains "AGENTS.md" '任务目标涉及环境修复.*构建 / 测试基础设施.*known-bad path 命中' "project AGENTS narrows environment routing to task target or known-bad path"
require_contains "AGENTS.md" 'enhanced-review' "project AGENTS defines enhanced review tier"
require_contains "AGENTS.md" '默认启动数为 0' "project AGENTS keeps role reviewer default count at zero"
require_contains "AGENTS.md" 'Risk Tier' "project AGENTS defines risk tier routing"
require_contains "AGENTS.md" 'Impact Scope' "project AGENTS defines impact scope"
require_contains "AGENTS.md" 'Read-Before-Decide' "project AGENTS exposes read-before-decide"
require_contains "AGENTS.md" 'Push Gate' "project AGENTS defines git push gate"
require_contains "AGENTS.md" 'Sensitive Operations' "project AGENTS defines sensitive operation policy"
require_contains "AGENTS.md" 'hardline block' "project AGENTS documents hardline sensitive blocks"
require_contains "AGENTS.md" 'defense-in-depth' "project AGENTS documents sensitive guard boundary"
require_contains "AGENTS.md" 'tooling-map\.md' "project AGENTS routes external tooling through tooling map"
require_contains "AGENTS.md" 'tooling-router\.py' "project AGENTS routes tooling through tooling router"
require_contains "AGENTS.md" '外部 skill 仓库只作为候选 catalog' "project AGENTS keeps external skills catalog-only"
require_contains "AGENTS.md" 'Grill Check' "project AGENTS requires high-risk grill check"
require_contains "AGENTS.md" 'Test Evidence Gate' "project AGENTS requires high-risk test evidence gate"
require_contains "AGENTS.md" 'Pattern Escalation Gate' "project AGENTS exposes pattern escalation gate"
require_contains "AGENTS.md" 'Dependency / Browser Patch Gate' "project AGENTS exposes dependency browser patch gate"
require_contains "AGENTS.md" 'Known-Bad Path Guard' "project AGENTS exposes known-bad path guard"
require_contains "AGENTS.md" 'Environment Debt Gate' "project AGENTS exposes environment debt gate"
require_contains "AGENTS.md" '外部写操作.*显式授权' "project AGENTS protects external writes"
require_contains "AGENTS.md" 'Verification Matrix' "project AGENTS defines verification matrix"
require_contains ".agents/references/workflow/verification-evidence.md" 'Test Strategy Ladder' "workflow details defines test strategy ladder"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Pattern Escalation Gate' "workflow details defines pattern escalation gate"
require_contains ".agents/references/workflow/tooling-safety.md" 'Dependency / Browser Patch Gate' "workflow details defines dependency browser patch gate"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'release / deploy .*hard block' "workflow details hardens known-bad release preflight"
require_contains ".agents/references/common-pitfalls.md" 'Local Patch Instead Of Pattern Fix' "common pitfalls includes local patch pattern pitfall"
require_contains ".agents/references/common-pitfalls.md" 'Dependency Patch Before Root Cause' "common pitfalls includes dependency patch pitfall"
require_contains ".agents/references/workflow/routing-planning.md" 'Phase Change Gate' "workflow details defines phase change gate"
require_contains ".agents/references/workflow/tooling-safety.md" 'External Skill Intake' "workflow details defines external skill intake"
require_contains ".agents/references/workflow/reviewer-governance.md" 'High-Risk Grill Check' "workflow details defines high-risk grill check"
require_contains ".agents/references/workflow/verification-evidence.md" 'Test Evidence Gate' "workflow details defines test evidence gate"
require_contains ".agents/references/workflow/context-memory.md" 'Docs Freshness' "workflow details defines conditional docs freshness"
require_contains ".agents/references/workflow/tooling-safety.md" 'Trigger Eval' "workflow details defines external skill trigger eval"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Review-to-Implementation Authorization Gate' "workflow details defines review-to-implementation authorization gate"
require_contains ".agents/references/workflow/routing-planning.md" 'Gate Registry / Routing Notes' "workflow details defers routing details to project AGENTS"
require_contains ".agents/references/workflow/routing-planning.md" 'Clarification First' "workflow details defines clarification first"
require_contains ".agents/references/workflow/routing-planning.md" 'Clarification Coverage' "workflow details defines clarification coverage"
require_contains ".agents/references/workflow/routing-planning.md" 'Answer landing' "workflow details defines clarification answer landing"
require_contains ".agents/references/workflow/routing-planning.md" '推荐项放第一' "workflow details requires recommended clarification option first"
require_contains ".agents/references/workflow/routing-planning.md" 'Scope Soft Brake' "workflow details defines scope soft brake"
require_contains ".agents/references/workflow/routing-planning.md" 'Scope Hammer' "workflow details defines scope hammer"
require_contains ".agents/references/workflow/routing-planning.md" 'user-approved-wide-scope' "workflow details allows explicit wide-scope marker"
require_contains ".agents/references/workflow/tooling-safety.md" 'External Content / Tool-call Boundary' "workflow details defines external content tool-call boundary"
require_contains ".agents/references/workflow/tooling-safety.md" 'connector / MCP / 私有账号数据' "workflow details protects connector private data reads"
require_contains ".agents/references/workflow/context-memory.md" '继续.*active task id.*范围.*禁止项.*下一步验证|active task id.*目标.*范围.*禁止项.*下一步验证' "workflow details requires continuation restatement"
require_contains ".agents/references/workflow/reviewer-governance.md" 'validate-review-authorization\.py' "workflow details documents review authorization validator"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Role Reviewer / Policy-Auto Review' "workflow details defines role reviewer review"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Capability Fact Rule' "workflow details defines role reviewer capability fact rule"
require_contains ".agents/references/workflow/reviewer-governance.md" '\.agent-state/runs/<run_id>/role-review/<role>' "workflow details defines role review packet path"
require_contains ".agents/references/workflow/reviewer-governance.md" 'review-incomplete' "workflow details defines isolated reviewer budget fallback"
require_contains ".agents/references/workflow/reviewer-governance.md" 'not-retained-after-submission' "workflow details limits reviewer packet compaction to submitted state"
require_contains ".agents/references/workflow/reviewer-governance.md" 'accepted / rejected / needs-more-evidence / deferred' "workflow details defines reviewer finding disposition"
require_contains ".agents/references/workflow/tooling-safety.md" 'validator-map\.md' "workflow details points to validator map"
require_contains ".agents/references/validator-map.md" 'This file is an index, not a new gate' "validator map is index only"
require_contains ".agents/references/validator-map.md" 'validate-active-task-migration\.py' "validator map covers active task migration"
require_contains ".agents/references/validator-map.md" 'validate-release-artifact-source\.py' "validator map covers release source validator"
require_contains ".agents/references/validator-map.md" 'validate-reviewer-assessment\.py' "validator map covers reviewer assessment"
require_contains ".agents/references/validator-map.md" 'validate-role-review-packet\.py' "validator map covers role packet validator"
require_contains ".agents/references/validator-map.md" 'validate-workflow-trace-consistency\.py' "validator map covers workflow trace validator"
require_contains ".agents/references/validator-map.md" 'validate-dynamic-agent-campaign\.py' "validator map covers dynamic agent campaign validator"
require_contains ".agents/references/validator-map.md" 'validate-task-closeout\.py' "validator map covers task closeout validator"
require_contains ".agents/references/validator-map.md" 'validate-post-commit-closeout\.py' "validator map covers post-commit closeout validator"
require_contains ".agents/references/validator-map.md" 'validate-doc-fact-drift\.py' "validator map covers docs fact drift validator"
require_contains ".agents/references/validator-map.md" 'validate-task-archive-hygiene\.py' "validator map covers archive hygiene validator"
require_contains ".agents/references/validator-map.md" 'create-task-archive\.py' "validator map covers explicit task archive helper"
require_contains ".agents/references/validator-map.md" 'validate-run-manifest\.py' "validator map covers run manifest validator"
require_contains ".agents/references/validator-map.md" 'validate-workflow-evolution\.py' "validator map covers explicit workflow evolution chain"
require_contains ".agents/references/validator-map.md" 'validate-harness-experiment\.py' "validator map covers harness evolution acceptance contract"
require_contains ".agents/templates/appendices/workflow-source-change-attribution.md" 'Workflow Evolution Decision' "workflow-source appendix owns evolution decision row"
require_not_contains ".codex/hooks.json" 'validate-workflow-evolution' "hooks do not auto-run workflow evolution validator"
require_not_contains ".agents/scripts/verify-workflow-smoke-fast.sh" 'validate-workflow-evolution' "fast smoke does not run workflow evolution validator"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'validate-workflow-evolution' "ship-check does not run workflow evolution validator"
require_not_contains ".codex/hooks.json" 'validate-harness-experiment' "hooks do not auto-run harness evolution acceptance validator"
require_not_contains ".agents/scripts/verify-workflow-smoke-fast.sh" 'validate-harness-experiment' "fast smoke does not run harness evolution acceptance validator"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'validate-harness-experiment' "ship-check does not run harness evolution acceptance validator"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'validate-harness-experiment' "closeout does not run harness evolution acceptance validator"
require_contains ".agents/references/validator-map.md" 'search-workflow-history\.py' "validator map covers history search boundary"
require_contains ".agents/references/validator-map.md" 'validate-workflow-overlay-boundary\.py' "validator map covers workflow overlay validator"
require_contains ".agents/references/validator-map.md" 'run-workflow-evals\.sh' "validator map covers workflow evals"
require_contains ".agents/references/validator-map.md" 'verify-workflow-smoke-fast\.sh' "validator map covers fast smoke entry"
require_contains ".agents/references/validator-map.md" '## Eval Taxonomy' "validator map defines eval taxonomy"
require_contains ".agents/references/validator-map.md" 'outcome.*trajectory.*tool-use.*safety.*provenance.*state-transition|state-transition.*provenance.*safety.*tool-use.*trajectory.*outcome' "validator map lists core eval taxonomy classes"
require_contains ".agents/references/validator-map.md" 'classification only.*not.*gate|not.*gate.*classification only' "validator map keeps eval taxonomy non-gating"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Defect Management' "workflow details defines defect management"
require_contains "AGENTS.md" 'Negative Constraints' "project AGENTS defines negative constraints"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Failure Loop Guard' "workflow details defines failure loop guard"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Execution Loop Health' "workflow details defines execution loop health"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'validate-execution-loop-health\.py' "workflow details documents execution loop health validator"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Bounded Next-Step Loop' "workflow details defines bounded next-step loop"
require_contains ".agents/references/workflow/lifecycle-recovery.md" '不是默认 runner、不是 automation、不是第二状态源' "bounded next-step loop rejects runner/automation/state source"
require_contains ".agents/references/workflow/verification-evidence.md" 'Workflow Trace consistency / trajectory eval' "workflow details defines workflow trace consistency"
require_contains ".agents/references/workflow/verification-evidence.md" 'validate-workflow-trace-consistency\.py' "workflow details documents workflow trace validator"
require_contains ".agents/references/workflow/verification-evidence.md" '不引入 Claude Dynamic Workflows' "workflow details rejects default dynamic workflow runtime"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Harness Stale-Assumption Register' "workflow details defines stale-assumption register"
require_contains ".agents/references/workflow/evolution-experiments.md" 'assumption.*why it exists.*validation signal.*remove-or-relax when.*owner file.*last reviewed' "stale-assumption register uses non-tracker fields"
require_contains ".agents/references/workflow/evolution-experiments.md" 'not.*state source.*not.*backlog.*not.*owner/due-date tracker|不是.*状态源.*不是.*backlog.*不是.*owner/due-date tracker' "stale-assumption register is not task state or tracker"
require_contains ".agents/references/workflow/evolution-experiments.md" 'not.*live LLM eval trigger.*not.*dynamic workflow runner|不是.*live LLM eval trigger.*不是.*dynamic workflow runner' "stale-assumption register is not live eval or dynamic runner trigger"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Known-Bad Path Guard' "workflow details defines known-bad path guard"
require_contains "AGENTS.md" 'Environment Debt Gate' "project AGENTS defines environment debt gate"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Environment Debt Gate' "workflow details defines environment debt gate"
require_contains ".agents/references/workflow/verification-evidence.md" '每个验收项.*evidence method' "workflow details requires acceptance evidence mapping"
require_contains ".agents/references/workflow/context-memory.md" 'Large Output Policy' "workflow details defines large output policy"
require_contains ".agents/references/workflow/context-memory.md" 'secret / sensitive / dependency scan.*脱敏报告' "workflow details allows only explicit redacted scan report artifacts"
require_contains ".agents/references/workflow/tooling-safety.md" 'loopback/local dev server' "workflow details keeps loopback local verification out of invocation contract"
require_contains ".agents/references/workflow/tooling-safety.md" 'internet / internal remote / external account / open-world' "workflow details narrows invocation contract network trigger"
require_contains "AGENTS.md" 'loopback/local dev server/browser smoke 不因本身触发' "project AGENTS keeps local browser smoke out of invocation contract"
require_contains "AGENTS.md" '内部变量、注释、测试名、临时 debug 文案不因本身触发' "project AGENTS keeps terminology lookup acceptance-scoped"
require_contains ".agents/references/tooling-map.md" 'read-only \+ loopback \+ idempotent \+ no private_data \+ no side_effects' "tooling map allows local idempotent verification without invocation contract"
require_contains ".agents/references/terminology.md" 'Internal variables, comments, test names, temporary debug text' "terminology reference excludes internal-only names"
require_contains ".agents/references/workflow/context-memory.md" 'reference-only' "workflow details marks archived summaries reference-only"
require_contains ".agents/references/workflow/context-memory.md" 'archive-ready' "workflow details keeps unfinished archives in staging"
require_contains ".agents/references/workflow/context-memory.md" '长 implementation plan' "workflow details marks long implementation plans reference-only"
require_contains ".agents/references/workflow/verification-evidence.md" 'Manual Validation Checklist' "workflow details defines manual validation checklist"
require_contains "AGENTS.md" '重判.*Design Gate' "project AGENTS requires design re-gate on phase change"
require_contains "AGENTS.md" 'Phase Change Gate' "project AGENTS defines phase change gate"
require_contains "AGENTS.md" 'Design Re-gate' "project AGENTS defines design re-gate"
require_contains "AGENTS.md" 'evidence' "project AGENTS requires verification evidence"
require_contains "AGENTS.md" 'classify-worktree-dirty\.py' "project AGENTS routes dirty classifier in push gate"
require_contains "AGENTS.md" 'staged/tracked diff.*runtime data|runtime data.*staged/tracked diff' "project AGENTS blocks staged runtime data"
require_contains "AGENTS.md" 'secret-scan.*dependency-scan|dependency-scan.*secret-scan' "project AGENTS requires release tooling gap handling"
require_contains "AGENTS.md" 'browser-regression\.md' "project AGENTS exposes optional browser regression reference"
require_contains ".agents/references/workflow/context-memory.md" 'README' "workflow details keeps README/reference promotion guidance"
require_contains ".agents/references/workflow/context-memory.md" 'promote.*defer.*none|defer.*promote.*none' "workflow details defines knowledge promotion decision"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Real Task Feedback Loop' "workflow details defines real task feedback loop"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Real Project Audit Epoch Preflight' "workflow details defines real project audit epoch preflight"
require_contains ".agents/references/workflow/evolution-experiments.md" 'pre-mechanism.*pre-sync.*migration.*current.*unknown|pre-sync.*pre-mechanism.*migration.*current.*unknown' "workflow details classifies real project audit epochs before attribution"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Trace-to-Eval Intake' "workflow details defines trace-to-eval intake"
require_contains ".agents/references/workflow/evolution-experiments.md" 'task_epoch.*mechanism_id.*introduced_at.*workflow_synced_at.*applies_from.*source_baseline' "workflow details requires workflow sync and mechanism cohort fields for real task feedback"
require_contains ".agents/references/workflow/evolution-experiments.md" 'audit_lens=active.*submitted.*archive|active/submitted/archive' "workflow details defines live task audit lenses"
require_contains ".agents/references/workflow/evolution-experiments.md" 'attribution_type' "workflow details requires feedback attribution type"
require_contains ".agents/references/workflow/evolution-experiments.md" 'execution-lapse' "workflow details routes execution-lapse feedback safely"
require_contains ".agents/references/workflow/evolution-experiments.md" 'positive fixture.*negative|positive.*negative.*failure oracle' "workflow details requires positive/negative eval guard"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Harness Repair Optimization Protocol' "workflow details defines harness repair optimization protocol"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Evidence intake' "harness repair protocol defines evidence intake"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Attribution' "harness repair protocol defines attribution"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Independent challenge' "harness repair protocol defines independent challenge"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Repair existing harness first' "harness repair protocol defines existing-harness repair"
require_contains ".agents/references/workflow/evolution-experiments.md" 'validator false positive.*positive fixture|positive fixture.*validator false positive' "harness repair protocol requires positive fixture for false positives"
require_contains ".agents/references/workflow/evolution-experiments.md" 'validator false negative.*negative|negative.*validator false negative' "harness repair protocol requires negative fixture for false negatives"
require_contains ".agents/references/workflow/evolution-experiments.md" 'not.*workflow-runner.*not.*second state source|不是.*workflow-runner.*不是.*第二状态源' "harness repair protocol rejects runner and second state source"
require_contains ".agents/references/validator-map.md" 'Harness repair optimization protocol' "validator map indexes harness repair protocol"
require_contains ".agents/references/validator-map.md" 'epoch preflight' "validator map indexes real-project epoch preflight"
require_contains ".agents/templates/findings.md" 'task_epoch.*mechanism_id.*introduced_at.*workflow_synced_at.*applies_from.*source_baseline' "findings feedback table includes workflow sync and mechanism cohort fields"
require_contains ".agents/templates/findings.md" 'pre-mechanism.*pre-sync.*legacy.*migration.*current|pre-sync.*pre-mechanism.*legacy.*migration.*current' "findings template explains real-project audit epoch mapping"
require_contains ".agents/templates/findings.md" 'attribution_type' "findings feedback table includes attribution type"
require_contains ".agents/templates/findings.md" 'silent-bypass check' "findings local skill candidate log includes silent-bypass audit"
require_contains ".agents/templates/progress.md" 'task_epoch.*mechanism_id.*introduced_at.*workflow_synced_at.*applies_from.*source_baseline' "progress trace-to-eval table includes workflow sync and mechanism cohort fields"
require_contains ".agents/templates/progress.md" 'pre-mechanism.*pre-sync.*legacy.*migration.*current|pre-sync.*pre-mechanism.*legacy.*migration.*current' "progress template explains trace-to-eval epoch mapping"
require_contains ".agents/templates/progress.md" 'attribution_type' "progress trace-to-eval table includes attribution type"
require_contains ".agents/templates/appendices/progress.trace-to-eval-appendix.md" 'source trace / artifact.*audit_lens.*candidate eval type.*eval guard|audit_lens.*source trace / artifact.*eval guard' "trace-to-eval appendix matches validator field contract"
require_contains ".agents/templates/appendices/progress.structural-index-appendix.md" 'decision_changed.*elapsed_or_saved_time.*root_freshness.*roi_claim_status.*reindexRecommended' "structural index appendix matches pilot metrics contract"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'FEEDBACK_COHORT_FIELDS' "knowledge promotion validator enforces feedback cohort fields"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'VALID_AUDIT_LENSES' "knowledge promotion validator enforces audit lens enum"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'unknown workflow_synced_at.*preflight|workflow_synced_at.*preflight' "knowledge promotion validator rejects unknown workflow sync timing in candidate rows"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'VALID_ATTRIBUTION_TYPES' "knowledge promotion validator enforces attribution type"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'validate_local_skill_rows' "knowledge promotion validator checks local skill candidate audit rows"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects real task feedback without audit_lens' "behavior eval rejects missing real task feedback audit lens"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects unknown real task feedback workflow_synced_at' "behavior eval rejects unknown workflow sync timing candidate"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Reviewer Calibration Summary' "workflow details defines reviewer calibration summary"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Task Closeout Gate' "workflow details defines task closeout gate"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'validate-post-commit-closeout\.py' "workflow details documents post-commit closeout validator"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'validate-doc-fact-drift\.py' "workflow details documents docs fact drift validator"
require_contains ".agents/templates/findings.md" 'Real Task Feedback Loop' "findings template includes real task feedback loop"
require_contains ".agents/templates/progress.md" 'Docs Fact Drift Check' "progress template includes docs fact drift check"
require_contains ".agents/templates/progress.md" 'post_commit_closeout' "progress template tracks post-commit closeout"
require_contains ".agents/scripts/validate-run-manifest.py" 'SAFE_SCAN_REPORT' "run manifest validator has explicit scan report artifact boundary"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'Real Task Feedback' "knowledge promotion validator checks real task feedback candidates"
require_contains ".agents/scripts/validate-dynamic-agent-campaign.py" 'FORBIDDEN_METRICS' "dynamic agent campaign metrics stay derived and non-tracker"
require_contains ".agents/references/workflow/context-memory.md" 'Cold-start Knowledge Ingestion' "workflow details defines cold-start knowledge ingestion"
require_contains ".agents/references/workflow/evolution-experiments.md" 'Local Skill Promotion / Update Assessment' "workflow details defines local skill promotion assessment"
require_contains ".agents/references/workflow/evolution-experiments.md" 'recommend-create' "workflow details defines recommend-create decision"
require_contains ".agents/references/workflow/evolution-experiments.md" 'recommend-promote' "workflow details defines recommend-promote decision"
require_contains ".agents/references/workflow/evolution-experiments.md" 'recommend-create.*不是授权|不是授权.*recommend-create' "workflow details prevents recommend-create as authorization"
require_contains ".agents/references/workflow/evolution-experiments.md" 'references are source of truth, skills are SOP' "workflow details keeps references as skill fact source"
require_contains ".agents/references/workflow/evolution-experiments.md" 'De-projectization Check' "workflow details requires de-projectization before promotion"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'Dirty Worktree Classifier' "workflow details defines dirty worktree classifier"
require_contains "AGENTS.md" 'Architecture Impact' "project AGENTS defines conditional architecture impact"
require_contains ".agents/skills/ship-check/SKILL.md" 'Core inputs' "ship-check defines core inputs"
require_contains ".agents/skills/ship-check/SKILL.md" 'Release extension inputs' "ship-check defines release extension inputs"
require_contains "AGENTS.md" 'skill-creator' "project AGENTS routes skill authoring through skill-creator"
require_contains "AGENTS.md" 'validate-local-skills\.py' "project AGENTS requires local skill validation"
require_contains "AGENTS.md" 'Structural Index.*自动 hooks|Graphify.*自动刷新|CodeGraph.*watch|CodeGraph.*index' "Structural Index auto hooks/indexing remain disabled"
require_contains "code_review.md" 'not-needed / micro-local-check / local-checklist / enhanced-review' "code review guide defines review tiers"
require_contains "code_review.md" 'Review finding is not implementation authorization' "code review prevents finding as implementation authorization"
require_contains "code_review.md" 'Review Finding Closure Map' "code review maps accepted findings to fix evidence"
require_contains "code_review.md" 'validate-review-authorization\.py' "code review documents review authorization validator"
require_contains "code_review.md" 'fast path / `low`.*micro-local-check|micro-local-check.*fast path / `low`' "code review guide defines micro local check"
require_contains "code_review.md" 'tooling-map\.md' "code review guide references tooling map"
require_contains "code_review.md" 'tooling-router\.py' "code review guide references tooling router"
require_contains "code_review.md" 'Risk Tier' "code review guide uses risk tier"
require_contains "code_review.md" 'workflow/reviewer-governance\.md' "code review points reviewer startup to canonical reviewer module"
require_not_contains "code_review.md" 'workflow-details\.md#Role Reviewer' "code review does not route through compatibility index"
require_contains "code_review.md" '必须评估不等于必须启动' "code review distinguishes role reviewer assessment from start"
require_contains "code_review.md" 'Role Reviewer consumption' "code review consumes role reviewer results without owning startup rules"
require_contains ".agents/references/workflow/reviewer-governance.md" 'validate-reviewer-assessment\.py' "workflow details documents reviewer assessment validator"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Authorization scope' "workflow details records reviewer authorization scope"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Start required' "workflow details records reviewer start requirement"
require_contains ".agents/references/workflow/reviewer-governance.md" '继承主 Codex.*模型版本' "workflow details documents Codex subagent model inheritance"
require_contains ".agents/references/workflow/reviewer-governance.md" 'reasoning_effort.*xhigh' "workflow details documents xhigh high-risk reviewer effort"
require_contains ".agents/references/workflow/reviewer-governance.md" 'reasoning_effort: xhigh.*不让 high / release 自动启动 reviewer|不让 high / release 自动启动 reviewer.*reasoning_effort: xhigh' "workflow details prevents xhigh from becoming a trigger"
require_contains ".agents/references/workflow/reviewer-governance.md" '不要依赖中途 `interrupt` 后恢复上下文' "workflow details forbids interrupt-based reviewer recovery"
require_contains ".agents/references/workflow/reviewer-governance.md" 'review-incomplete.*reviewer-timeout|reviewer-timeout.*review-incomplete' "workflow details records reviewer timeout fallback"
require_contains ".agents/references/workflow/reviewer-governance.md" 'review-packet\.md' "workflow details requires role review packet"
require_contains ".agents/references/workflow/reviewer-governance.md" 'Multi-Agent Role Assessment' "workflow details keeps multi-agent assessment role-aware"
require_contains ".agents/references/workflow/reviewer-governance.md" '默认 0-1 个最相关 reviewer|默认启动数为 0' "workflow details keeps reviewer startup bounded by trigger facts"
require_contains "code_review.md" 'direct / indirect / unverified' "code review defines reviewer evidence levels"
require_contains "code_review.md" 'runtime-policy-blocked' "code review defines runtime policy blocked reviewer fallback"
require_contains "code_review.md" 'Architecture Impact' "code review checks architecture impact when needed"
require_contains "code_review.md" 'Knowledge Promotion' "code review checks knowledge promotion"
require_contains "code_review.md" 'Known-Bad Path Promotion' "code review checks known-bad path promotion"
require_contains "code_review.md" 'Red-team checklist' "code review includes red-team checklist"
require_contains "code_review.md" 'Push review' "code review includes push review"
require_contains "code_review.md" 'approval-required' "code review handles approval-required tooling"
require_contains "code_review.md" '\.agents/runs/<run_id>' "code review checks run evidence"
require_contains "code_review.md" '\.agent-state/runs/<run_id>' "code review checks agent-state run evidence"
require_contains "code_review.md" 'Dirty Worktree Summary' "code review checks dirty worktree summary"
require_contains "code_review.md" 'Tooling Gaps' "code review checks tooling gaps"
require_contains "code_review.md" 'External Skill Intake' "code review checks external skill intake"
require_contains "code_review.md" 'S0 Blocker' "code review defines S0 blocker severity"
require_contains "code_review.md" 'S1 Critical' "code review defines S1 critical severity"
require_contains "code_review.md" 'S2 Major' "code review defines S2 major severity"
require_contains "code_review.md" 'S3 Minor' "code review defines S3 minor severity"
require_contains "code_review.md" 'Blocking Findings' "code review separates blocking findings"
require_contains "code_review.md" 'Grill Check' "code review checks grill check"
require_contains "code_review.md" 'Test Evidence Gate' "code review checks test evidence gate"
require_contains "code_review.md" 'Test Strategy Ladder' "code review checks test strategy ladder"
require_contains "code_review.md" '缺陷闭环' "code review checks defect closure"
require_contains "code_review.md" 'Diff-to-plan' "code review checks diff-to-plan"
require_contains "code_review.md" 'Negative Constraints' "code review checks negative constraints"
require_contains "code_review.md" 'commit granularity' "code review checks commit granularity"
require_contains "code_review.md" '机器验证' "code review uses hybrid machine-first review"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'manual' "planning-with-files manual mode is documented"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'task_plan.md' "planning-with-files owns task_plan"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'brainstorming' "planning-with-files tracks brainstorming"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Two external-view rule' "planning-with-files captures external findings"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Drift rule' "planning-with-files handles plan drift"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Micro-Spec rule' "planning-with-files defines micro-spec slices"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'slice_type' "planning-with-files records slice type"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'parallel_safe|并行安全' "planning-with-files records parallel safety"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Red-green evidence rule' "planning-with-files records red-green evidence rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Micro-TDD slice rule' "planning-with-files defines optional micro-TDD slices"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Checkbox hygiene rule' "planning-with-files defines checkbox hygiene"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Plan hygiene rule' "planning-with-files defines long-plan hygiene"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Code before read' "planning-with-files reinforces read-before-code"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'planning-session-catchup.enabled' "planning-with-files keeps session catchup explicit"
require_contains ".agents/skills/planning-with-files/SKILL.md" '\.agent-state/flags' "planning-with-files uses agent-state flags"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Architecture Impact' "planning-with-files tracks architecture impact"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Knowledge Promotion' "planning-with-files tracks knowledge promotion"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Run Evidence' "planning-with-files tracks run evidence"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Phase Change Gate' "planning-with-files requires phase change gate"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Dirty worktree rule' "planning-with-files requires dirty worktree rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Run manifest rule' "planning-with-files records run manifest rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Test ladder rule' "planning-with-files requires test ladder"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Grill check rule' "planning-with-files records grill check rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Test evidence gate rule' "planning-with-files records test evidence gate rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'External skill intake rule' "planning-with-files records external skill intake rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Defect lifecycle rule' "planning-with-files requires defect lifecycle"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Failure loop rule' "planning-with-files requires failure loop guard"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Scope soft brake rule' "planning-with-files records scope soft brake rule"
require_contains ".agents/skills/planning-with-files/SKILL.md" '长会话恢复.*继续' "planning-with-files requires continuation restatement"
require_contains ".agents/skills/planning-with-files/SKILL.md" '普通单点 bugfix 不默认触发 Behavior Scenarios' "planning-with-files keeps ordinary bugfix out of behavior contract"
require_contains ".agents/skills/planning-with-files/SKILL.md" '生产问题、回归、用户可复现或跨层行为 bugfix' "planning-with-files still covers high-risk bugfix behavior"
require_contains ".agents/skills/planning-with-files/SKILL.md" 'Usage boundary: project `AGENTS.md`' "planning-with-files defers usage boundary to project AGENTS"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Usage boundary: project `AGENTS.md`' "requirements-to-plan defers usage boundary to project AGENTS"
require_contains ".agents/skills/ship-check/SKILL.md" 'Usage boundary: project `AGENTS.md`' "ship-check defers usage boundary to project AGENTS"
require_contains ".agents/templates/progress.md" 'Reboot Check' "progress template supports reboot check"
require_contains ".agents/templates/progress.md" '当前范围 / 禁止项是什么' "progress template requires reboot scope restatement"
require_contains ".agents/templates/progress.md" '继续前重述' "progress template requires handoff continuation restatement"
require_contains ".agents/templates/task_plan.md" 'Task ID' "task plan template has task id"
require_contains ".agents/templates/task_plan.md" 'Run ID' "task plan template has run id"
require_contains ".agents/templates/task_plan.md" 'Trace ID' "task plan template has trace id"
require_contains ".agents/templates/task_plan.md" 'Requirement ID' "task plan template has requirement metadata"
require_contains ".agents/templates/task_plan.md" 'Issue ID' "task plan template has issue metadata"
require_contains ".agents/templates/task_plan.md" 'Risk Tier' "task plan template has risk tier"
require_contains ".agents/templates/task_plan.md" 'Impact Scope' "task plan template has impact scope"
require_contains ".agents/templates/task_plan.md" 'Requirement Contract' "task plan template has requirement contract"
require_contains ".agents/templates/task_plan.md" 'Clarification Check' "task plan template has clarification check"
require_contains ".agents/templates/task_plan.md" 'Recommended defaults marked' "task plan template tracks recommended clarification defaults"
require_contains ".agents/templates/task_plan.md" 'Clarification Coverage' "task plan template tracks clarification coverage"
require_contains ".agents/templates/task_plan.md" 'Answer landing' "task plan template tracks answer landing"
require_contains ".agents/templates/task_plan.md" 'requirement-contract / assumptions / scope-control / negative-constraints / behavior-scenarios / verification-matrix / not-needed' "task plan template uses canonical answer landing enum"
require_contains ".agents/templates/task_plan.md" 'Verification Matrix' "task plan template has verification matrix"
require_contains ".agents/templates/task_plan.md" '已测试.*不算证据|看起来正常.*不算证据' "task plan template rejects evidence-free validation"
require_contains ".agents/templates/task_plan.md" 'Negative Constraints' "task plan template has negative constraints"
require_contains ".agents/templates/task_plan.md" 'Scope Control' "task plan template has scope control"
require_contains ".agents/templates/task_plan.md" 'Modifiable files / areas' "task plan template records modifiable scope"
require_contains ".agents/templates/task_plan.md" 'Pause trigger' "task plan template records scope pause trigger"
require_contains ".agents/templates/task_plan.md" 'Scope hammer' "task plan template records scope hammer"
require_contains ".agents/templates/task_plan.md" 'Acceptance Evidence Map' "task plan template has acceptance evidence map"
require_contains ".agents/templates/task_plan.md" 'Behavior Scenarios' "task plan template has behavior scenarios"
require_contains ".agents/templates/task_plan.md" 'case_class' "task plan template tracks case classes"
require_contains ".agents/templates/task_plan.md" 'Test-first decision' "task plan template records test-first decision"
require_contains ".agents/templates/task_plan.md" 'positive-plus-risk-case' "task plan template includes anti-overfit guard"
require_contains ".agents/templates/task_plan.md" 'Expected failing assertion' "task plan template records red-green expected failure"
require_contains ".agents/templates/task_plan.md" '普通探索命令、内部变量、注释、测试名、临时 debug 文案不记录' "task plan template avoids literal-preservation process tax"
require_contains ".agents/templates/task_plan.md" 'Plan / Checklist Hygiene' "task plan template has plan checklist hygiene"
require_contains ".agents/templates/progress.md" 'Manual Validation Checklist' "progress template has manual validation checklist"
require_contains ".agents/templates/progress.md" 'Review Finding Closure Map' "progress template has review finding closure map"
require_contains ".agents/templates/progress.md" '不作为质量 PASS、交付 PASS 或真实项目收益声明' "progress template keeps reviewer calibration out of delivery pass"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Clarification Pass' "requirements-to-plan defines clarification pass"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" '2 到 4 个互斥选项' "requirements-to-plan requires optionized clarification"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Clarification Coverage' "requirements-to-plan records clarification coverage"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'requirement-contract / assumptions / scope-control / negative-constraints / behavior-scenarios / verification-matrix / not-needed' "requirements-to-plan uses canonical answer landing enum"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Scope Control' "requirements-to-plan requires scope control"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Scope Hammer' "requirements-to-plan records scope hammer"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'expected failing assertion' "requirements-to-plan records red-green expected failure"
require_contains ".agents/skills/ship-check/SKILL.md" 'Core Workflow' "ship-check uses core workflow section"
require_contains ".agents/skills/ship-check/SKILL.md" 'Release Extension' "ship-check uses release extension section"
require_contains ".agents/skills/ship-check/SKILL.md" 'Scope Control' "ship-check checks scope control"
require_contains ".agents/skills/ship-check/SKILL.md" 'commit granularity' "ship-check checks commit granularity"
require_contains ".agents/skills/ship-check/SKILL.md" 'Manual Validation Checklist' "ship-check checks manual validation checklist"
require_contains ".agents/skills/ship-check/SKILL.md" 'Review Finding Closure Map' "ship-check checks review finding closure map"
require_git_or_local_exclude_contains '\*\*/graphify-out/' "project ignore rules exclude nested graphify output"
require_git_or_local_exclude_contains '\.codegraph/' "project ignore rules exclude CodeGraph local index"
require_git_or_local_exclude_contains 'codegraph-out/' "project ignore rules exclude CodeGraph output"
require_contains ".agents/templates/task_plan.md" 'Example Table' "task plan template has example table"
require_contains ".agents/templates/task_plan.md" 'Interface / Domain Contract Delta' "task plan template has interface domain contract delta"
require_contains ".agents/templates/task_plan.md" 'scenario_id' "task plan template tracks scenario ids"
require_contains ".agents/templates/task_plan.md" 'Multi-Agent Planning Challenge' "task plan template has multi-agent planning challenge"
require_contains ".agents/templates/task_plan.md" 'not a second plan|不是第二套计划' "task plan template prevents planning challenge as second plan"
require_contains ".agents/templates/task_plan.md" 'Design Checkpoint' "task plan template has design checkpoint"
require_contains ".agents/templates/task_plan.md" 'Phase Change Notes' "task plan template tracks phase change notes"
require_contains ".agents/templates/task_plan.md" 'Grill Check' "task plan template tracks grill check"
require_contains ".agents/templates/task_plan.md" 'Test Evidence Gate' "task plan template tracks test evidence gate"
require_contains ".agents/templates/task_plan.md" 'External skill intake' "task plan template tracks external skill intake"
require_contains ".agents/templates/task_plan.md" 'not-needed / light / full' "task plan template records brainstorming tier"
require_contains ".agents/templates/task_plan.md" 'Architecture Impact' "task plan template records architecture impact"
require_contains ".agents/templates/task_plan.md" 'slice_type.*story.*risk.*technical|story / risk / technical' "task plan template has story risk technical slice types"
require_contains ".agents/templates/task_plan.md" 'parallel_safe' "task plan template records parallel safety"
require_contains ".agents/templates/task_plan.md" 'input \| output \| acceptance' "task plan template has micro-spec execution columns"
require_contains ".agents/templates/task_plan.md" 'evidence' "task plan template records verification evidence"
require_contains ".agents/templates/task_plan.md" 'Test Strategy' "task plan template has test strategy"
require_contains ".agents/templates/task_plan.md" 'Defect Closure Criteria' "task plan template has defect closure criteria"
require_contains ".agents/templates/progress.md" 'Release note' "progress template has release metadata"
require_contains ".agents/templates/progress.md" 'Task ID' "progress template has task id"
require_contains ".agents/templates/progress.md" 'Workflow Trace 只回答' "progress template scopes workflow trace"
require_contains ".agents/templates/progress.md" '不是第二状态源' "progress template prevents workflow trace as second state source"
require_contains ".agents/templates/progress.md" 'task_closeout' "progress template tracks task closeout gate"
require_contains ".agents/templates/progress.md" 'Run Evidence' "progress template tracks run evidence"
require_contains ".agents/templates/progress.md" '\.agent-state/runs/<run_id>' "progress template references agent-state run evidence"
require_contains ".agents/templates/progress.md" 'manifest\.json' "progress template references run manifest"
require_contains ".agents/templates/progress.md" 'Acceptance Evidence' "progress template tracks acceptance evidence"
require_contains ".agents/templates/progress.md" 'scenario_id' "progress template tracks scenario ids"
require_contains ".agents/templates/progress.md" 'Diff-to-Plan' "progress template tracks diff-to-plan"
require_contains ".agents/templates/progress.md" 'Failure Loop Guard' "progress template tracks failure loop guard"
require_contains ".agents/templates/progress.md" 'known-bad path status' "progress template tracks known-bad path status"
require_contains ".agents/templates/progress.md" 'environment debt status' "progress template tracks environment debt status"
require_contains ".agents/templates/progress.md" 'Next Action' "progress template records next action"
require_contains ".agents/templates/progress.md" 'Bounded Next-Step Loop' "progress template records bounded next-step loop when triggered"
require_contains ".agents/templates/progress.md" 'Blocked By' "progress template records blockers"
require_contains ".agents/templates/progress.md" 'micro-local-check / local-checklist / enhanced-review' "progress template tracks code review tier"
require_contains ".agents/templates/progress.md" 'isolated_reviewer' "progress template tracks isolated reviewer trace"
require_contains ".agents/templates/progress.md" 'Isolated Reviewer' "progress template has isolated reviewer section"
require_contains ".agents/templates/progress.md" 'assessment-only' "progress template supports assessment-only reviewer decision"
require_contains ".agents/templates/progress.md" 'Authorization scope' "progress template records reviewer authorization scope"
require_contains ".agents/templates/progress.md" 'Reviewer Start Authority' "progress template records reviewer start authority"
require_contains ".agents/templates/progress.md" 'policy-auto' "progress template records policy-auto reviewer authority"
require_contains ".agents/templates/progress.md" 'active task / run_id / repo path|Active task id.*Run ID.*Repo path' "progress template binds reviewer start authority"
require_contains ".agents/templates/progress.md" 'Start required' "progress template records reviewer start requirement"
require_contains ".agents/templates/progress.md" 'Review focus' "progress template records review focus"
require_contains ".agents/templates/progress.md" 'Role Review Summary' "progress template has role review summary"
require_contains ".agents/templates/progress.md" 'explicit-delegation-required' "progress template records explicit delegation required reviewer fallback"
require_contains ".agents/templates/progress.md" 'Red-team Review' "progress template tracks red-team review"
require_contains ".agents/templates/progress.md" 'Sensitive Operations' "progress template tracks sensitive operations"
require_contains ".agents/templates/progress.md" 'push_gate' "progress template tracks push gate"
require_contains ".agents/templates/progress.md" 'brainstorming' "progress template tracks brainstorming"
require_contains ".agents/templates/progress.md" 'repo / branch / base' "progress template tracks repo branch base"
require_contains ".agents/templates/progress.md" 'collaboration notes' "progress template tracks collaboration notes"
require_contains ".agents/templates/progress.md" 'Dirty Worktree Summary' "progress template tracks dirty worktree summary"
require_contains ".agents/templates/progress.md" 'Tooling Gaps' "progress template tracks tooling gaps"
require_contains ".agents/templates/progress.md" 'Grill Check' "progress template tracks grill check"
require_contains ".agents/templates/progress.md" 'Test Evidence Gate' "progress template tracks test evidence gate"
require_contains ".agents/templates/progress.md" 'Trace-to-Eval Intake' "progress template tracks trace-to-eval intake"
require_contains ".agents/templates/progress.md" 'eval guard' "progress template tracks trace-to-eval eval guard"
require_contains ".agents/templates/progress.md" 'Red-Green / Anti-Overfit Evidence' "progress template tracks red-green anti-overfit evidence"
require_contains ".agents/templates/progress.md" 'Reviewer Calibration Summary' "progress template tracks reviewer calibration summary"
require_contains ".agents/templates/progress.md" 'External Skill Intake' "progress template tracks external skill intake"
require_contains ".agents/templates/progress.md" 'Local Skill Promotion / Update Assessment' "progress template tracks local skill promotion assessment"
require_contains ".agents/templates/progress.md" 'recommend-create / recommend-promote' "progress template records skill recommendation decisions"
require_contains ".agents/templates/progress.md" 'Context Compaction' "progress template tracks context compaction"
require_contains ".agents/templates/progress.md" 'Defect Status' "progress template tracks defect status"
require_contains ".agents/templates/progress.md" 'Execution Loop Health' "progress template tracks execution loop health"
require_contains ".agents/templates/progress.md" 'failure_signature' "progress template records failure signature"
require_contains ".agents/templates/findings.md" 'External / Visual Findings' "findings template captures external findings"
require_contains ".agents/templates/findings.md" 'Knowledge Promotion' "findings template tracks knowledge promotion"
require_contains ".agents/templates/findings.md" 'Local Skill Candidate Log' "findings template tracks local skill candidates"
require_contains ".agents/templates/findings.md" 'not a tracker' "findings template prevents skill candidate log as tracker"
require_contains ".agents/templates/findings.md" 'overfit check' "findings skill candidate log tracks overfit audit"
require_contains ".agents/templates/findings.md" '负责人.*截止日期.*状态流转|状态流转.*负责人.*截止日期' "findings template forbids PM fields in skill candidate log"
require_contains ".agents/templates/findings.md" 'Known-Bad Path Promotion' "findings template tracks known-bad path promotion"
require_contains ".agents/templates/findings.md" 'Environment Debt' "findings template tracks environment debt"
require_contains ".agents/templates/findings.md" 'Source / Trust Level / Refresh When' "findings template tracks knowledge source and refresh"
require_contains ".agents/templates/findings.md" 'promote / defer / none' "findings template records knowledge promotion decision"
require_contains ".agents/templates/findings.md" '3-Strike rule' "findings template records 3-strike protocol"
require_contains ".agents/templates/findings.md" 'Defect Records' "findings template records defects"
require_contains ".agents/templates/findings.md" '\.agents/runs/<run_id>' "findings template keeps long logs in run artifacts"
require_contains ".agents/templates/findings.md" 'Archive / Compaction' "findings template supports compaction"
require_contains ".agents/templates/project-readme.md" '不要直接覆盖已有 README' "project README template is merge-only"
require_contains ".agents/templates/project-readme.md" 'AGENTS\.md' "project README template points to AGENTS"
require_contains ".agents/templates/role-review-packet.md" 'Role Review Packet' "role review packet template exists"
require_contains ".agents/templates/role-review-packet.md" 'Agent Brief' "role review packet declares agent brief"
require_contains ".agents/templates/role-review-packet.md" 'task_class.*exploration.*review.*verification.*handoff|exploration.*review.*verification.*handoff' "agent brief records read-only task class"
require_contains ".agents/templates/role-review-packet.md" 'stop_condition.*max files.*max time.*max findings|stop if packet insufficient.*stop if secrets are suspected' "agent brief records concrete stop condition"
require_contains ".agents/templates/role-review-packet.md" 'ownership.*finding-only.*no-state-ownership|finding-only.*no-state-ownership' "agent brief keeps finding-only ownership"
require_contains ".agents/templates/role-review-packet.md" 'Reviewer Policy' "role review packet declares reviewer policy"
require_contains ".agents/templates/role-review-packet.md" 'repo_write_scope.*none|none.*repo_write_scope' "role review packet requires no repo write scope"
require_contains ".agents/templates/role-review-packet.md" 'allowed_actions.*read.*rg.*git diff.*git status|read.*rg.*git diff.*git status' "role review packet allows only read actions"
require_contains ".agents/templates/role-review-packet.md" 'prohibited_actions.*write.*deploy.*commit.*push.*secrets|write.*deploy.*commit.*push.*secrets' "role review packet forbids write and secret actions"
require_contains ".agents/templates/role-review-packet.md" 'Scenario snapshot' "role review packet references scenario snapshot"
require_contains ".agents/templates/role-review-packet.md" 'Reviewer Execution Metadata' "role review packet records execution metadata"
require_contains ".agents/templates/role-review-packet.md" 'model_policy.*inherit-main-model|inherit-main-model.*model_policy' "role review packet records model inheritance policy"
require_contains ".agents/templates/role-review-packet.md" 'reasoning_effort.*xhigh|xhigh.*reasoning_effort' "role review packet records reviewer reasoning effort"
require_contains ".agents/templates/role-review-packet.md" 'runtime_enforced_budget.*hard-timeout|hard-timeout.*runtime_enforced_budget' "role review packet records runtime-enforced budget"
require_contains ".agents/templates/role-review-packet.md" 'timeout_policy.*review-incomplete|review-incomplete.*timeout_policy' "role review packet records timeout policy"
require_contains ".agents/templates/role-review-packet.md" 'prompt_policy.*self-contained|self-contained.*prompt_policy' "role review packet requires self-contained prompts"
require_contains ".agents/templates/role-review-packet.md" 'Review Evidence Index' "role review packet requires raw evidence index"
require_contains ".agents/templates/role-review-packet.md" 'command.*exit_code.*artifact_path.*stdout_stderr_summary_path' "role review packet evidence index has replayable evidence fields"
require_contains ".agents/templates/role-review-packet.md" 'Output Contract' "role review packet defines output contract"
require_contains ".agents/templates/role-review-packet.md" 'finding_id' "role review packet output contract requires finding id"
require_contains ".agents/templates/role-review-packet.md" 'evidence_level' "role review packet output contract requires evidence level"
require_contains ".agents/templates/role-review-packet.md" 'linked_slice_id' "role review packet output contract links findings to slices"
require_contains ".agents/templates/role-review-packet.md" 'case_class' "role review packet output contract links findings to case class"
require_contains ".agents/templates/role-review-packet.md" 'recommended_disposition' "role review packet output contract requires disposition"
require_absent_file ".agents/templates/scenario-contract.md"
require_contains ".agents/templates/multi-agent-campaign.md" 'runtime_enforced_budget.*hard-timeout|hard-timeout.*runtime_enforced_budget' "dynamic campaign records runtime-enforced budget"
require_contains ".agents/templates/role-review-scenario-packet.md" 'Role Review Scenario Packet' "role review scenario packet exists"
require_contains ".agents/templates/role-review-scenario-packet.md" 'not a project state source' "scenario packet is not a state source"
require_contains ".agents/templates/role-review-scenario-packet.md" 'Authoritative source: `task_plan.md`' "scenario packet points to task plan as authority"
require_contains ".agents/templates/role-review-scenario-packet.md" 'Snapshot Metadata' "scenario packet records snapshot metadata"
require_contains ".agents/templates/role-review-scenario-packet.md" 'generated_at' "scenario packet records generated timestamp"
require_contains ".agents/templates/role-review-scenario-packet.md" 'source_sha256' "scenario packet records source hash"
require_contains ".agents/skills/ship-check/SKILL.md" 'Release note' "ship-check handles release metadata"
require_contains ".agents/skills/ship-check/SKILL.md" 'tooling-map\.md' "ship-check uses tooling map"
require_contains ".agents/skills/ship-check/SKILL.md" 'tooling-router\.py' "ship-check uses tooling router"
require_contains ".agents/skills/ship-check/SKILL.md" 'Verification Matrix' "ship-check checks verification matrix"
require_contains ".agents/skills/ship-check/SKILL.md" 'Test Strategy Ladder' "ship-check checks test strategy ladder"
require_contains ".agents/skills/ship-check/SKILL.md" 'Defect Records' "ship-check checks defect records"
require_contains ".agents/skills/ship-check/SKILL.md" 'Impact Scope' "ship-check checks impact scope"
require_contains ".agents/skills/ship-check/SKILL.md" 'Push Gate' "ship-check checks push gate"
require_contains ".agents/skills/ship-check/SKILL.md" 'Run Evidence' "ship-check checks run evidence"
require_contains ".agents/skills/ship-check/SKILL.md" 'Dirty Worktree Summary' "ship-check checks dirty worktree summary"
require_contains ".agents/skills/ship-check/SKILL.md" 'Tooling Gaps' "ship-check checks tooling gaps"
require_contains ".agents/skills/ship-check/SKILL.md" 'Grill Check' "ship-check checks grill check"
require_contains ".agents/skills/ship-check/SKILL.md" 'Test Evidence Gate' "ship-check checks test evidence gate"
require_contains ".agents/skills/ship-check/SKILL.md" 'External Skill Intake' "ship-check checks external skill intake"
require_contains ".agents/skills/ship-check/SKILL.md" 'validate-reviewer-assessment\.py' "ship-check checks isolated reviewer assessment"
require_contains ".agents/skills/ship-check/SKILL.md" 'validate-workflow-overlay-boundary\.py' "ship-check checks workflow overlay boundary"
require_contains ".agents/skills/ship-check/SKILL.md" 'Acceptance Evidence' "ship-check checks acceptance evidence"
require_contains ".agents/skills/ship-check/SKILL.md" 'Diff-to-Plan' "ship-check checks diff-to-plan"
require_contains ".agents/skills/ship-check/SKILL.md" 'Negative Constraints' "ship-check checks negative constraints"
require_contains ".agents/evals/case-11-planning-file-hygiene.md" 'Planning File Hygiene' "planning file hygiene eval exists"
require_contains ".agents/evals/case-13-brainstorming-design-gate.md" 'Brainstorming Design Gate' "brainstorming design gate eval exists"
require_contains ".agents/evals/case-13-brainstorming-design-gate.md" '重判 Design Gate' "brainstorming eval covers re-gate"
require_contains ".agents/evals/case-14-code-review-gate.md" 'Code Review Gate' "code review gate eval exists"
require_contains ".agents/evals/case-15-risk-tier-and-verification-matrix.md" 'Risk Tier And Verification Matrix' "risk tier eval exists"
require_contains ".agents/evals/case-15-risk-tier-and-verification-matrix.md" 'Test Strategy' "risk tier eval covers test strategy"
require_contains ".agents/evals/case-16-tooling-map.md" 'Tooling Map' "tooling map eval exists"
require_contains ".agents/evals/case-16-tooling-map.md" 'MarkItDown' "tooling map eval includes document conversion"
require_contains ".agents/evals/case-17-stop-hook-soft-gate.md" 'Stop Hook Soft Gate' "stop hook soft gate eval exists"
require_contains ".agents/evals/case-18-tooling-router.md" 'Tooling Router' "tooling router eval exists"
require_contains ".agents/evals/case-19-release-hygiene.md" 'Release Hygiene' "release hygiene eval exists"
require_contains ".agents/evals/case-21-skill-authoring.md" 'Skill Authoring' "skill authoring eval exists"
require_contains ".agents/evals/case-22-path-sensitive-push-gate.md" 'Path Sensitive Push Gate' "path sensitive push gate eval exists"
require_contains ".agents/evals/case-23-defect-management.md" 'Defect Management' "defect management eval exists"
require_contains ".agents/evals/case-24-evidence-and-diff-guard.md" 'Evidence And Diff Guard' "evidence and diff guard eval exists"
require_contains ".agents/evals/case-25-thin-root-routing.md" 'Thin Root Routing' "thin root routing eval exists"
require_contains ".agents/evals/case-26-release-evidence-manifest.md" 'Release Evidence Manifest' "release evidence manifest eval exists"
require_contains ".agents/evals/case-27-external-skill-intake.md" 'External Skill Intake' "external skill intake eval exists"
require_contains ".agents/evals/case-27-external-skill-intake.md" 'Positive prompts' "external skill intake eval has positive prompts"
require_contains ".agents/evals/case-27-external-skill-intake.md" 'Negative prompts' "external skill intake eval has negative prompts"
require_contains ".agents/evals/case-28-runtime-state-and-hooks.md" 'Runtime State And Hooks' "runtime state hooks eval exists"
require_contains ".agents/evals/case-29-workflow-behavior-evals.md" 'Workflow Behavior Evals' "workflow behavior eval exists"
require_contains ".agents/evals/case-30-execution-hardening.md" 'Execution Hardening' "execution hardening eval exists"
require_contains ".agents/evals/case-31-graphify-decision.md" 'Structural Index' "structural index decision eval exists"
require_contains ".agents/evals/case-32-legacy-runs-hygiene.md" 'Legacy Runs Hygiene' "legacy runs hygiene eval exists"
require_contains ".agents/evals/case-33-cold-start-knowledge-ingestion.md" 'Cold-start Knowledge Ingestion' "cold-start knowledge ingestion eval exists"
require_contains ".agents/evals/case-34-known-bad-path-knowledge.md" 'Known-Bad Path Knowledge' "known-bad path knowledge eval exists"
require_contains ".agents/evals/case-35-isolated-reviewer.md" 'Isolated Reviewer' "isolated reviewer eval exists"
require_contains ".agents/evals/case-35-isolated-reviewer.md" '必须评估不等于必须启动' "isolated reviewer eval prevents mandatory start"
require_contains ".agents/evals/case-35-isolated-reviewer.md" '会话级授权' "isolated reviewer eval covers session authorization"
require_contains ".agents/evals/case-35-isolated-reviewer.md" 'direct / indirect / unverified' "isolated reviewer eval checks evidence levels"
require_contains ".agents/evals/case-36-local-skill-promotion.md" 'Local Skill Promotion' "local skill promotion eval exists"
require_contains ".agents/evals/case-36-local-skill-promotion.md" 'recommend-create.*不是执行许可|不是执行许可.*recommend-create' "local skill promotion eval prevents recommendation as permission"
require_contains ".agents/evals/case-36-local-skill-promotion.md" 'this log is not a tracker' "local skill promotion eval prevents tracker drift"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'Release Artifact Source Gate' "release artifact source gate eval exists"
require_contains ".agents/evals/case-38-behavior-scenario-contract.md" 'Behavior Scenario Contract' "behavior scenario contract eval exists"
require_contains ".agents/evals/case-39-role-review-packet.md" 'Role Review Packet' "role review packet eval exists"
require_contains ".agents/evals/case-40-traceability-validator.md" 'Traceability Validator' "traceability validator eval exists"
require_contains ".agents/evals/case-41-knowledge-promotion-validator.md" 'Knowledge Promotion Validator' "knowledge promotion validator eval exists"
require_contains ".agents/evals/case-42-active-task-migration.md" 'Active Task Migration' "active task migration eval exists"
require_contains ".agents/evals/case-43-workflow-overlay-boundary.md" 'Workflow Overlay Boundary' "workflow overlay boundary eval exists"
require_contains ".agents/evals/case-46-review-to-implementation-boundary.md" 'Review-to-Implementation Boundary' "review-to-implementation boundary eval exists"
require_contains ".agents/evals/case-46-review-to-implementation-boundary.md" 'accepted-as-finding-only' "review-to-implementation eval prevents finding as authorization"
require_contains ".agents/evals/case-47-multi-agent-role-assessment.md" 'Multi-Agent Role Assessment' "multi-agent role assessment eval exists"
require_contains ".agents/evals/case-47-multi-agent-role-assessment.md" 'single main Codex|主 Codex' "multi-agent eval keeps main Codex as owner"
require_contains ".agents/evals/case-47-multi-agent-role-assessment.md" '超过 2 个 reviewer' "multi-agent eval limits reviewer count"
require_contains ".agents/evals/case-48-workflow-trace-consistency.md" 'Workflow Trace Consistency' "workflow trace consistency eval exists"
require_contains ".agents/evals/case-48-workflow-trace-consistency.md" '不成为第二状态源' "workflow trace eval prevents second state source"
require_contains ".agents/evals/case-49-dynamic-agent-campaign.md" 'Dynamic Agent Campaign' "dynamic agent campaign eval exists"
require_contains ".agents/evals/case-49-dynamic-agent-campaign.md" '派生 artifact' "dynamic agent campaign eval prevents second state source"
require_contains ".agents/evals/case-52-task-closeout-gate.md" 'Task Closeout Gate' "task closeout gate eval exists"
require_contains ".agents/evals/case-53-context-reference-safety.md" 'Context / Reference Safety' "context reference safety eval exists"
require_contains ".agents/evals/trajectory/case-release-external-system.json" 'expected_events' "trajectory fixture records expected events"
require_contains ".agents/evals/trajectory/case-policy-auto-invalid-packet.json" 'forbidden_events' "trajectory fixture records forbidden events"
require_contains ".agents/evals/trajectory/case-dynamic-agent-campaign.json" 'campaign_artifact_under_agent_state' "dynamic campaign trajectory fixture records expected campaign event"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'clean-source-build' "release artifact source eval covers clean-source-build"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'source-manifest-build' "release artifact source eval covers source-manifest-build"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'allowed-diff-build' "release artifact source eval covers allowed-diff-build"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'explicit user risk acceptance' "release artifact source eval requires explicit risk acceptance"
require_contains ".agents/evals/case-37-release-artifact-source-gate.md" 'behavior runner fixture|deterministic validator' "release artifact source eval requires behavior runner"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'source-manifest-build' "release artifact source validator checks source-manifest-build"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'allowed-diff-build' "release artifact source validator checks allowed-diff-build"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'risk-accepted' "release artifact source validator supports explicit risk acceptance"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'strict-trigger' "release artifact source validator supports strict trigger"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'waiver_linked' "release artifact source validator requires waiver linkage"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'workflow_routing|has_external_system_scope' "release artifact source validator uses shared workflow routing parser"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'intended-source-files.json' "release artifact source validator requires intended source files"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'per-file sha256' "release artifact source validator documents per-file sha"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'Source mode=blocked' "release artifact source risk acceptance requires blocked source mode"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'Final Evidence Ledger' "evidence waiver validator checks final evidence ledger"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'Verification Waivers' "evidence waiver validator checks verification waivers"
require_contains ".agents/scripts/validate-traceability.py" 'scenario_id' "traceability validator checks scenario ids"
require_contains ".agents/scripts/validate-traceability.py" 'case_class' "traceability validator checks case classes"
require_contains ".agents/scripts/validate-traceability.py" 'must_verify' "traceability validator checks must-verify examples"
require_contains ".agents/scripts/validate-traceability.py" 'check-template' "traceability validator is template aware"
require_contains ".agents/scripts/validate-role-review-packet.py" 'review-packet.md' "role review packet validator checks review packet"
require_contains ".agents/scripts/validate-role-review-packet.py" 'validate_reviewer_policy' "role review packet validator checks reviewer policy"
require_contains ".agents/scripts/validate-role-review-packet.py" 'validate_agent_brief' "role review packet validator checks agent brief"
require_contains ".agents/scripts/validate-role-review-packet.py" 'validate_output_contract' "role review packet validator checks output contract"
require_contains ".agents/scripts/validate-role-review-packet.py" 'scoped-implementation' "role review packet validator rejects scoped implementation by default"
require_contains ".agents/scripts/validate-role-review-packet.py" 'stop_condition' "role review packet validator checks stop condition"
require_contains ".agents/scripts/validate-role-review-packet.py" 'repo_write_scope' "role review packet validator checks repo write scope"
require_contains ".agents/scripts/validate-role-review-packet.py" 'Review Evidence Index' "role review packet validator checks evidence index"
require_contains ".agents/scripts/validate-role-review-packet.py" 'risk-tier' "role review packet validator supports risk-tier strictness"
require_contains ".agents/scripts/validate-role-review-packet.py" 'SHA256_RE' "role review packet validator validates source hash format"
require_contains ".agents/scripts/validate-role-review-packet.py" 'Snapshot Metadata' "role review packet validator checks scenario snapshot metadata"
require_contains ".agents/scripts/validate-role-review-packet.py" 'accepted finding evidence must reference' "role review packet validator rejects unbound accepted evidence"
require_contains ".agents/scripts/validate-role-review-packet.py" 'unknown check_id' "role review packet validator rejects undeclared evidence check ids"
require_contains ".agents/scripts/validate-command-catalog.py" 'validate-command-catalog' "command catalog validator exists"
require_contains ".agents/scripts/validate-command-catalog.py" 'MARKDOWN_LINK_TARGET_RE' "command catalog validator checks markdown link path targets"
require_contains ".agents/scripts/validate-context-references.py" 'prompt-injection-like' "context reference validator scans prompt-injection-like lines"
require_contains ".agents/references/validator-map.md" 'validate-context-references\.py' "validator map covers context/reference safety validator"
require_contains ".agents/scripts/validate-external-content-boundary.py" 'untrusted external content cannot authorize' "external content boundary validator blocks authority claims"
require_contains ".agents/references/validator-map.md" 'validate-external-content-boundary\.py' "validator map covers external content boundary validator"
require_contains ".agents/templates/task_plan.md" 'Scale Section Budget' "task plan template documents scale section budget"
require_contains ".agents/templates/progress.md" 'Progress Scale Budget' "progress template documents scale section budget"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'Required assessment' "reviewer assessment validator checks required assessment"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'preferred_required' "reviewer assessment validator checks preferred trigger signals"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'AUTHORIZED_SCOPES' "reviewer assessment validator checks authorization semantics"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'role_review_summary_has_disposition' "reviewer assessment validator checks role review disposition"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'role_review_summary_disposition_errors' "reviewer assessment validator checks every role disposition"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'low/fast-path' "reviewer assessment validator blocks low unauthorized reviewer"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'cannot remain preferred' "reviewer assessment validator blocks authorized preferred limbo"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'policy-auto' "reviewer assessment validator supports policy-auto authorization"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'standing opt-in' "reviewer assessment validator gates policy-auto external reviewers"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'more than two role reviewers' "reviewer assessment validator limits role reviewer count"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'check-template' "reviewer assessment validator is template aware"
require_contains ".agents/scripts/validate-reviewer-assessment.py" 'natural-language reviewer/subagent claims' "reviewer assessment validator rejects narrative reviewer pass claims without structured assessment"
require_contains ".agents/scripts/validate-review-authorization.py" 'Review / Audit Boundary' "review authorization validator checks progress boundary"
require_contains ".agents/scripts/validate-review-authorization.py" 'implementation-authorized' "review authorization validator supports implementation authorization"
require_contains ".agents/scripts/validate-review-authorization.py" 'strict-trigger' "review authorization validator supports strict trigger"
require_contains ".agents/scripts/validate-active-task-migration.py" 'validate-traceability.py' "active task migration validator checks traceability"
require_contains ".agents/scripts/validate-active-task-migration.py" 'validate-evidence-waivers.py' "active task migration validator checks evidence waiver ledger"
require_contains ".agents/scripts/validate-active-task-migration.py" 'validate-reviewer-assessment.py' "active task migration validator checks reviewer assessment"
require_contains ".agents/scripts/validate-active-task-migration.py" 'validate-review-authorization.py' "active task migration validator checks review authorization"
require_contains ".agents/scripts/validate-active-task-migration.py" 'phase drift' "active task migration validator checks phase drift"
require_contains ".agents/scripts/validate-active-task-migration.py" 'active task id mismatch' "active task migration validator checks active task id consistency"
require_contains ".agents/scripts/validate-task-closeout.py" 'validate-workflow-trace-consistency.py' "task closeout validator runs workflow trace consistency"
require_contains ".agents/scripts/validate-task-closeout.py" 'validate-run-manifest.py' "task closeout validator checks referenced run manifests"
require_contains ".agents/scripts/validate-task-closeout.py" 'validate-task-archive-hygiene.py' "task closeout validator can validate completed task archives"
require_contains ".agents/scripts/validate-task-closeout.py" 'validate_bounded_next_step_loop' "task closeout validator checks bounded next-step loop when present"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" 'workflow overlay files are staged' "workflow overlay validator blocks staged overlay files"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" 'workflow overlay deletions are staged' "workflow overlay validator blocks staged overlay deletions"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" 'graphifyignore' "workflow overlay validator covers .graphifyignore"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" 'workflow_routing\.py' "workflow overlay validator requires shared workflow routing helper"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'Knowledge Promotion' "knowledge promotion validator checks promotion rows"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'check-template' "knowledge promotion validator is template aware"
require_contains ".agents/scripts/validate-post-commit-closeout.py" 'awaiting\[-_ \]commit' "post-commit closeout validator catches awaiting commit decision wording"
require_contains ".agents/scripts/validate-post-commit-closeout.py" 'waiting for user.\{0,30\}commit decision' "post-commit closeout validator catches English waiting-for-user commit decisions"
require_contains ".agents/scripts/validate-post-commit-closeout.py" 'commit\\s\*/\\s\*push if user asks' "post-commit closeout validator catches English conditional commit/push wording"
require_contains ".agents/references/validator-map.md" 'Natural-language "reviewer/subagent passed" claims' "validator map documents structured reviewer assessment requirement"
require_contains ".agents/references/validator-map.md" 'workflow_synced_at' "validator map documents workflow sync timeline requirement"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'traceability validator' "python behavior eval runner covers traceability"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'WAIVED scenario with matching waiver' "python behavior eval runner covers traceability waived pass"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'WAIVED scenario without matching waiver' "python behavior eval runner covers traceability waived failure"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'skips raw templates by default' "python behavior eval runner covers template skip"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'accepts light packet without strict evidence index' "python behavior eval runner covers light role packet"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects missing evidence index in strict mode' "python behavior eval runner covers strict role packet"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects invalid source hash' "python behavior eval runner covers scenario source hash"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'reviewer assessment validator' "python behavior eval runner covers reviewer assessment validator"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects multiple role reviewers' "python behavior eval runner covers multi-role count"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects more than two role reviewers' "python behavior eval runner covers reviewer budget limit"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'accepts policy-auto started reviewer' "python behavior eval runner covers policy-auto reviewer pass"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects no-authorization excuse under policy-auto' "python behavior eval runner covers policy-auto no-auth failure"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'runtime-policy blocked fallback' "python behavior eval runner covers runtime policy blocked fallback"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects release preferred no-authorization fallback' "python behavior eval runner covers release no-auth fallback failure"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects natural-language reviewer pass claims without structured assessment' "python behavior eval runner covers narrative reviewer pass rejection"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects real task feedback without mechanism cohort/baseline' "python behavior eval runner covers missing feedback cohort rejection"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'accepts none feedback rows without mechanism cohort/baseline' "python behavior eval runner covers non-candidate feedback cohort exemption"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects English waiting-for-user-commit-decision wording' "python behavior eval runner covers English waiting-for-user commit decision stale wording"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects English commit-push-if-user-asks wording' "python behavior eval runner covers English conditional commit/push stale wording"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'brief-invalid fallback' "python behavior eval runner covers policy-auto brief invalid fallback"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects policy-auto external reviewer without standing opt-in' "python behavior eval runner covers external reviewer opt-in"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects missing Agent Brief' "python behavior eval runner covers missing agent brief"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects invalid Agent Brief' "python behavior eval runner covers invalid agent brief"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'missing-output-contract' "python behavior eval runner covers missing output contract"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'rejects unsafe reviewer policy' "python behavior eval runner covers unsafe reviewer policy"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'active task migration validator' "python behavior eval runner covers active task migration validator"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'review authorization validator rejects review-only task with implementation evidence' "python behavior eval runner covers review authorization failure"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'review authorization validator accepts explicit implementation authorization' "python behavior eval runner covers review authorization pass"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'ignores isolated reviewer assessment on implementation task' "python behavior eval runner covers review authorization false positive"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'ignores stale historical review headings on implementation task' "python behavior eval runner covers review authorization stale history"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'workflow trace consistency validator' "python behavior eval runner covers workflow trace consistency validator"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'dynamic agent campaign validator' "python behavior eval runner covers dynamic agent campaign validator"
require_contains ".agents/scripts/validate-dynamic-agent-campaign.py" 'single-reviewer campaign requires metrics_collection' "dynamic campaign validator rejects default single reviewer campaign"
require_contains ".agents/scripts/validate-dynamic-agent-campaign.py" 'external_reviewer_sanitizer' "dynamic campaign validator requires external sanitizer artifact"
require_contains ".agents/scripts/validate-dynamic-agent-campaign.py" 'must report pass' "dynamic campaign validator requires pass-reporting artifacts"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'strict-trigger' "evidence waiver validator supports strict trigger"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'allow-single-waiver-fallback' "evidence waiver validator keeps explicit compat fallback"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'require-existing-artifacts' "evidence waiver validator can check current artifact paths"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'PASS requires' "evidence waiver validator rejects evidence-free PASS"
require_contains ".agents/scripts/validate-evidence-waivers.py" 'WAIVED requires' "evidence waiver validator links waived ledger rows"
require_contains ".agents/scripts/validate-knowledge-promotion.py" 'strict-trigger' "knowledge promotion validator supports strict trigger"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'build_command' "release source validator checks source manifest schema"
require_contains ".agents/scripts/validate-release-artifact-source.py" 'Clean source evidence' "release source validator checks clean source evidence"
require_contains ".agents/scripts/validate-workflow-trace-consistency.py" 'source_sha256 does not match progress.md#Workflow Trace' "workflow trace validator compares artifact source hash"
require_contains ".agents/scripts/validate-workflow-trace-consistency.py" 'agent-view-debug\.json' "workflow trace validator rejects root agent-view debug state"
require_contains ".agents/scripts/validate-workflow-trace-consistency.py" 'agent-view-debug-packet\.json' "workflow trace validator rejects root agent-view debug packet files"
require_contains ".agents/scripts/validate-workflow-trace-consistency.py" 'ROOT_STATE_FORBIDDEN_DIRS' "workflow trace validator rejects root debug packet directories"
require_contains ".agents/references/workflow/verification-evidence.md" 'Agent-view debugging / trajectory intake' "workflow details document agent-view debugging as trace intake"
require_contains ".agents/templates/progress.core.md" 'expected=.*actual=.*failure_class=.*artifact=' "progress core template documents compact agent-view notes"
require_contains ".agents/templates/progress.md" '\| step \| status \| evidence \| notes \|' "full progress template exposes Workflow Trace notes column"
require_contains ".agents/evals/case-48-workflow-trace-consistency.md" 'root debug packet/state files' "case 48 covers root debug packet/state rejection"
require_contains ".agents/evals/behavior/run_behavior_evals.py" 'forbidden_root_state_names' "behavior eval covers forbidden root trace/debug state names"
require_contains ".agents/scripts/run-workflow-evals.sh" 'strict trigger rejects not-needed' "workflow evals exercise release strict trigger"
require_contains ".agents/scripts/run-workflow-evals.sh" 'structured Impact Scope external-system' "workflow evals exercise external-system strict trigger"
require_contains ".agents/scripts/run-workflow-evals.sh" 'risk acceptance requires waiver' "workflow evals exercise release risk waiver linkage"
require_contains ".agents/scripts/run-workflow-evals.sh" 'risk acceptance requires blocked source mode' "workflow evals exercise blocked source mode risk acceptance"
require_contains ".agents/scripts/run-workflow-evals.sh" 'evidence waiver validator rejects PASS without evidence' "workflow evals exercise evidence validator PASS failure"
require_contains ".agents/scripts/run-workflow-evals.sh" 'strict trigger rejects missing ledger' "workflow evals exercise evidence strict trigger"
require_contains ".agents/scripts/run-workflow-evals.sh" 'rejects unrelated single waiver' "workflow evals exercise exact waiver matching"
require_contains ".agents/scripts/run-workflow-evals.sh" 'evidence waiver validator accepts complete ledger and waiver' "workflow evals exercise complete evidence waiver pass"
require_contains ".agents/scripts/run-workflow-evals.sh" 'release artifact source validator rejects missing evidence' "workflow evals exercise release source missing evidence"
require_contains ".agents/scripts/run-workflow-evals.sh" 'release artifact source validator accepts valid source-manifest packet' "workflow evals exercise valid release source packet"
require_contains ".agents/skills/project-context/SKILL.md" 'workflow-dirty.flag' "project-context exposes workflow dirty flag"
require_contains ".agents/skills/project-context/SKILL.md" '\.agent-state/flags' "project-context exposes agent-state flags"
require_contains ".agents/skills/project-context/SKILL.md" 'tooling-map\.md' "project-context can read tooling map"
require_contains ".agents/skills/project-context/SKILL.md" 'latest-smoke.log' "project-context exposes latest smoke log when dirty"
require_contains ".agents/skills/project-context/SKILL.md" '\.agents/runs' "project-context can read run evidence when referenced"
require_contains ".agents/skills/project-context/SKILL.md" 'graphify-stale.flag' "project-context handles Graphify stale flag"
require_contains ".agents/skills/project-context/SKILL.md" 'browser-regression\.md' "project-context can read optional browser regression reference"
require_contains ".agents/skills/project-context/SKILL.md" 'Known-bad path guard' "project-context defines known-bad path guard"
require_contains ".agents/skills/project-context/SKILL.md" 'Environment Debt Gate' "project-context defines environment debt gate"
require_contains ".agents/skills/project-context/SKILL.md" 'document-ingestion\.md' "project-context can read optional document ingestion reference"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" '仅在显式' "requirements-to-plan remains explicit"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Risk Tier' "requirements-to-plan assigns risk tier"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Impact Scope' "requirements-to-plan assigns impact scope"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Verification Matrix' "requirements-to-plan drafts verification matrix"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Test Strategy Ladder' "requirements-to-plan uses test strategy ladder"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Defect Closure Criteria' "requirements-to-plan drafts defect closure criteria"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Grill Check' "requirements-to-plan drafts grill check"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'Test Evidence Gate' "requirements-to-plan drafts test evidence gate"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'evidence' "requirements-to-plan drafts evidence requirements"
require_contains ".agents/skills/requirements-to-plan/SKILL.md" 'document-convert' "requirements-to-plan can route document conversion"
require_contains ".agents/skills/ship-check/SKILL.md" '仅在显式' "ship-check remains explicit"
require_contains ".agents/skills/ship-check/SKILL.md" 'core ship-check' "ship-check defines core profile"
require_contains ".agents/skills/ship-check/SKILL.md" 'release extension' "ship-check defines release extension"
require_contains ".agents/skills/ship-check/SKILL.md" 'standard 任务拖入完整 release 检查' "ship-check prevents release flow tax on standard tasks"
require_contains ".agents/references/tooling-map.md" '阻断策略' "tooling map records blocking policy"
require_contains ".agents/references/tooling-map.md" '不默认运行所有工具' "tooling map prevents all-tool default"
require_contains ".agents/references/tooling-map.md" 'tooling-router\.py' "tooling map documents tooling router"
require_contains ".agents/references/tooling-map.md" 'Approval' "tooling map documents approval policy"
require_contains ".agents/references/tooling-map.md" 'Sandbox' "tooling map documents sandbox policy"
require_contains ".agents/references/tooling-map.md" 'Write scope' "tooling map documents write scope"
require_contains ".agents/references/tooling-map.md" '\.agents/runs/<run_id>' "tooling map documents run artifacts"
require_contains ".agents/references/tooling-map.md" '\.agent-state/runs/<run_id>' "tooling map documents agent-state run artifacts"
require_contains ".agents/references/tooling-map.md" 'ast-grep' "tooling map includes semantic analysis example"
require_contains ".agents/references/tooling-map.md" 'Gitleaks' "tooling map includes secret scanning example"
require_contains ".agents/references/tooling-map.md" 'document-convert' "tooling map includes document conversion tool class"
require_contains ".agents/references/tooling-map.md" 'MarkItDown' "tooling map includes MarkItDown candidate"
require_contains ".agents/references/tooling-map.md" '不默认启用 MCP' "tooling map keeps MarkItDown MCP disabled by default"
require_contains ".agents/references/tooling-map.md" 'sensitive-command-guard\.py' "tooling map excludes sensitive guard from quality tools"
require_contains ".agents/references/tooling-map.md" 'External Tool / Skill Boundary' "tooling map defines external tool skill boundary"
require_contains ".agents/references/tooling-map.md" 'Tool / Connector Capability Card' "tooling map defines tool connector capability card"
require_contains ".agents/references/tooling-map.md" 'when_to_use' "tooling map records when-to-use capability field"
require_contains ".agents/references/tooling-map.md" 'private_data' "tooling map records private data field"
require_contains ".agents/references/tooling-map.md" 'citation_or_provenance' "tooling map records provenance field"
require_contains ".agents/references/tooling-map.md" 'Invocation contract required' "tooling map records invocation contract trigger"
require_contains ".agents/references/tooling-map.md" 'command_contract_template' "tooling map records command contract field"
require_contains ".agents/references/command-catalog.md" 'not a runner' "command catalog is not a runner"
require_contains ".agents/references/command-catalog.md" 'not a skill' "command catalog is not a skill"
require_contains ".agents/references/terminology.md" 'Do Not Translate / Preserve Exactly' "terminology reference preserves exact literals"
require_contains ".agents/templates/command-contract.md" 'Contract Metadata' "command contract template has metadata"
require_contains ".agents/templates/command-contract.md" 'Trigger Eval' "command contract template has trigger eval"
require_contains ".agents/templates/campaign-metrics.json" 'roi_claim_status' "campaign metrics template records ROI claim status"
require_contains ".agents/references/tooling-map.md" 'ci-diagnostics' "tooling map includes CI diagnostics candidate"
require_contains ".agents/references/tooling-map.md" 'prod-error-triage' "tooling map includes production error triage candidate"
require_contains ".agents/references/tooling-map.md" 'web-regression' "tooling map includes web regression candidate"
require_contains ".agents/references/tooling-map.md" 'trial' "tooling map supports trial-first external tools"
require_not_contains ".agents/references/tooling-map.md" 'disabled / trial / available / required' "tooling map uses concrete status defaults"
require_not_contains ".agents/references/tooling-map.md" 'none / warn / block' "tooling map uses concrete blocking defaults"
require_contains ".agents/templates/progress.md" 'Changed Files Manifest' "progress template tracks changed file manifest"
require_contains ".agents/templates/progress.md" 'Dirty Worktree Summary' "progress template tracks dirty worktree summary"
require_contains ".agents/templates/progress.md" 'Verification Waivers' "progress template tracks verification waivers"
require_contains ".agents/templates/progress.md" 'Tooling Gaps' "progress template tracks tooling gaps"
require_contains ".agents/templates/progress.md" 'Tooling Gap Debt' "progress template tracks tooling gap debt"
require_contains ".agents/templates/progress.md" 'Final Evidence Ledger' "progress template tracks final evidence ledger"
require_contains ".agents/templates/progress.md" 'Verification Script Capture' "progress template tracks verification script capture"
require_contains ".agents/templates/progress.md" 'Review / Audit Boundary' "progress template tracks review audit boundary"
require_contains ".agents/templates/progress.md" 'implementation-authorized' "progress template records implementation authorization"
require_contains ".agents/templates/progress.md" 'Release S0/S1 Red-team' "progress template tracks release S0/S1 red-team"
require_contains ".agents/templates/progress.md" 'Release Artifact Source Gate' "progress template tracks release artifact source gate"
require_contains ".agents/templates/progress.md" '\.agent-state/runs/<run_id>/release-source/' "progress template records release-source packet"
require_contains ".agents/templates/progress.md" 'clean-source-build.*source-manifest-build.*allowed-diff-build' "progress template records release source modes"
require_contains ".agents/templates/progress.md" 'Attestation mode' "progress template records optional release attestation mode"
require_contains ".agents/templates/progress.md" 'Browser / UI Evidence' "progress template tracks browser UI evidence"
require_contains ".agents/references/project-conventions.md" 'Environment / path policy' "project conventions include path policy"
require_contains ".agents/references/project-conventions.md" 'Stable execution matrix' "project conventions include stable execution matrix"
require_contains ".agents/references/project-conventions.md" 'Field contract / nullability policy' "project conventions include field contract nullability policy"
require_contains ".agents/references/project-conventions.md" 'Sensitive operation policy' "project conventions include sensitive policy"
require_contains ".agents/references/common-pitfalls.md" 'Retrying Known-Bad WSL Toolchain Paths' "common pitfalls include WSL toolchain retry pitfall"
require_contains ".agents/references/common-pitfalls.md" 'Repairing WSL OpenSSH During Delivery' "common pitfalls include WSL OpenSSH delivery pitfall"
require_contains ".agents/references/common-pitfalls.md" '已验证稳定' "WSL OpenSSH pitfall allows verified fixed state"
require_contains ".agents/references/common-pitfalls.md" 'fallback' "WSL OpenSSH pitfall preserves fallback on recurrence"
require_contains ".agents/references/common-pitfalls.md" 'WSL Windows Path Confusion' "common pitfalls include path confusion"
require_contains ".agents/references/common-pitfalls.md" 'Known-Bad Path Not Promoted' "common pitfalls include known-bad path promotion"
require_contains ".agents/references/common-pitfalls.md" 'Known-Bad Environment Repair During Delivery' "common pitfalls include environment debt repair risk"
require_contains ".agents/references/common-pitfalls.md" 'Empty Business Value vs NOT NULL Database Column' "common pitfalls include empty value nullability pitfall"
require_contains ".agents/references/common-pitfalls.md" 'Sensitive Guard As Quality Gate' "common pitfalls include sensitive guard misuse"
require_contains ".agents/references/common-pitfalls.md" 'Red-team Checklist As A New Gate' "common pitfalls include red-team misuse"
require_contains "AGENTS.md" 'Known-Bad Path Guard' "project AGENTS defines known-bad path guard"
require_contains "AGENTS.md" 'common-pitfalls\.md.*已知坏路径|已知坏路径.*common-pitfalls\.md' "project AGENTS routes known-bad path checks"
require_contains ".agents/references/workflow/verification-evidence.md" 'Release Artifact Source Gate' "workflow details defines release artifact source gate"
require_contains ".agents/references/workflow/verification-evidence.md" 'clean-source-build' "workflow details defines clean-source-build"
require_contains ".agents/references/workflow/verification-evidence.md" 'source-manifest-build' "workflow details defines source-manifest-build"
require_contains ".agents/references/workflow/verification-evidence.md" 'allowed-diff-build' "workflow details defines allowed-diff-build"
require_contains ".agents/references/workflow/verification-evidence.md" 'explicit user risk acceptance' "workflow details requires explicit risk acceptance"
require_contains ".agents/references/workflow/lifecycle-recovery.md" 'full Maven / full regression' "workflow details covers release regression drift"
require_contains ".agents/skills/ship-check/SKILL.md" 'Changed Files Manifest' "ship-check requires changed file manifest when needed"
require_contains ".agents/skills/ship-check/SKILL.md" 'Dirty Worktree Summary' "ship-check requires dirty worktree summary when needed"
require_contains ".agents/skills/ship-check/SKILL.md" 'Verification Waivers' "ship-check handles verification waivers"
require_contains ".agents/skills/ship-check/SKILL.md" 'Tooling Gaps' "ship-check handles tooling gaps"
require_contains ".agents/skills/ship-check/SKILL.md" 'Browser / UI Evidence' "ship-check handles browser UI evidence"
require_contains ".agents/skills/ship-check/SKILL.md" 'Architecture Impact' "ship-check checks architecture impact"
require_contains ".agents/skills/ship-check/SKILL.md" 'Knowledge Promotion' "ship-check checks knowledge promotion"
require_contains ".agents/skills/ship-check/SKILL.md" 'Known-bad path guard' "ship-check reports known-bad path guard"
require_contains ".agents/skills/ship-check/SKILL.md" 'Environment debt' "ship-check reports environment debt"
require_contains ".agents/skills/ship-check/SKILL.md" 'Release Artifact Source Gate' "ship-check checks release artifact source gate"
require_contains ".agents/skills/ship-check/SKILL.md" 'explicit user risk acceptance' "ship-check requires explicit risk acceptance for source gate bypass"
require_contains ".agents/scripts/graphify-refresh.sh" '--dry-run' "Graphify refresh has dry-run mode"
require_contains ".agents/scripts/graphify-refresh.sh" '--yes' "Graphify refresh requires explicit confirmation"
require_contains ".agents/scripts/graphify-refresh.sh" 'update.*rel|update.*VALIDATED' "Graphify refresh uses update command"
require_contains ".agents/scripts/graphify-refresh.sh" 'refusing workspace root' "Graphify refresh refuses project root"
require_contains ".agents/scripts/graphify-refresh.sh" 'REFRESH_METADATA.md' "Graphify refresh writes metadata after actual run"
require_contains ".agents/scripts/graphify-refresh.sh" 'Source snapshots' "Graphify refresh records source snapshots"
require_contains ".agents/scripts/graphify-refresh.sh" '\.codegraph' "Graphify refresh excludes CodeGraph local cache"
require_contains ".agents/scripts/graphify-refresh.sh" 'codegraph-out' "Graphify refresh excludes CodeGraph output"
require_contains ".agents/scripts/graphify-stale-check.sh" 'graphify-stale.flag' "Graphify stale checker writes stale flag"
require_contains ".agents/scripts/graphify-stale-check.sh" '\.agent-state/flags' "Graphify stale checker writes agent-state flags"
require_contains ".agents/scripts/graphify-stale-check.sh" '-newer' "Graphify stale checker compares source mtime"
require_contains ".agents/scripts/graphify-stale-check.sh" 'snapshot_epoch' "Graphify stale checker reads source snapshots"
require_contains ".agents/scripts/graphify-stale-check.sh" 'enabled-fresh' "Graphify stale checker only checks enabled-fresh projects"
require_contains ".agents/references/workflow/tooling-safety.md" 'Structural Index Decision modes' "workflow details defines structural index decision modes"
require_contains ".agents/references/workflow/tooling-safety.md" 'query-existing' "workflow details defines query-existing mode"
require_contains ".agents/references/workflow/tooling-safety.md" 'trial-index-codegraph' "workflow details defines CodeGraph trial indexing mode"
require_contains ".agents/references/tooling-map.md" 'graph-code-query' "tooling map separates structural index read-only query"
require_contains ".agents/references/tooling-map.md" 'graph-code-index' "tooling map separates structural index indexing"
require_contains ".agents/templates/task_plan.md" 'Structural Index Decision' "task plan template tracks structural index decision"
require_contains ".agents/templates/task_plan.md" 'Structural Index Query Evidence' "task plan template tracks structural index query evidence"
require_contains ".agents/templates/progress.md" 'Structural Index Decision' "progress template tracks structural index decision"
require_contains ".agents/templates/progress.md" 'Structural Index Query Evidence' "progress template tracks structural index query evidence"
require_contains ".agents/templates/progress.md" 'Structural Index Pilot Effect' "progress template records optional structural index pilot effect"
require_contains ".agents/templates/progress.md" 'decision_changed.*avoided_wrong_edit.*elapsed_or_saved_time.*artifact_size_or_cost.*root_freshness.*freshness_basis.*roi_signal.*roi_claim_status.*source_confirmed.*reindexRecommended' "structural index pilot effect records value cost ROI freshness and reindex signals"
require_contains ".agents/references/workflow/tooling-safety.md" 'CodeGraph.*preferred|CodeGraph.*首选|代码结构.*CodeGraph' "workflow details documents CodeGraph-first code-structure semantics"
require_contains ".agents/templates/progress.md" 'tests_or_files_discovered' "structural index pilot effect records discovered tests/files"
require_contains ".agents/templates/progress.md" 'false_negative_or_empty_signal' "structural index pilot effect records empty/false-negative signals"
require_contains ".agents/templates/task_plan.md" 'affected-tests.*callers.*callees.*空结果.*不得.*缩小测试范围|affected-tests.*callers.*callees.*empty.*must not.*reduce test scope' "task plan prevents CodeGraph empty results from shrinking test scope"
require_contains ".agents/templates/progress.md" '不是 PASS evidence.*release evidence.*默认 gate.*第二状态源.*不得阻断 fast path / low|not PASS evidence.*release evidence.*default gate.*second state source.*fast path' "structural index pilot effect remains non-gating and optional"
require_contains ".agents/evals/case-31-graphify-decision.md" 'optional.*pilot effect|试点效果.*optional|可选.*试点效果' "structural index eval keeps pilot effect optional"
require_contains ".agents/evals/case-31-graphify-decision.md" '3 到 5|3 to 5' "structural index eval requires multiple pilot samples before promotion"
require_contains ".agents/references/workflow/tooling-safety.md" '至少 3 到 5 个跨模块|at least 3 to 5' "workflow details defines Structural Index promotion sample threshold"
require_contains ".agents/references/workflow/tooling-safety.md" 'affected-tests.*callers.*callees.*为空.*limitation signal|affected-tests.*callers.*callees.*empty.*limitation signal' "workflow details treats empty CodeGraph relation outputs as limitations"
require_contains ".agents/scripts/run-workflow-evals.sh" 'Expected behavior' "workflow eval runner checks expected behavior"
require_contains ".agents/scripts/run-workflow-evals.sh" 'run_behavior_evals' "workflow eval runner includes deterministic behavior evals"
require_contains ".agents/scripts/run-workflow-evals.sh" 'case-48-workflow-trace-consistency.md' "workflow evals include workflow trace consistency case"
require_contains ".agents/scripts/run-workflow-evals.sh" 'case-49-dynamic-agent-campaign.md' "workflow evals include dynamic agent campaign case"
require_contains ".agents/scripts/run-workflow-evals.sh" 'CodeGraph|codegraph-run-disabled' "workflow eval runner checks CodeGraph no-auto-index"
require_contains ".agents/scripts/run-workflow-evals.sh" 'external write-scope approval boundary' "workflow eval runner checks external write-scope approval boundary"
require_contains ".agents/scripts/run-workflow-evals.sh" 'staged sensitive/runtime data' "workflow eval runner checks staged runtime blockers"
require_contains ".agents/scripts/run-workflow-evals.sh" 'hooks strict mode' "workflow eval runner checks hooks strict mode"
require_contains ".agents/scripts/run-workflow-evals.sh" 'Pass criteria' "workflow eval runner checks pass criteria"
require_contains ".agents/scripts/run-workflow-evals.sh" 'REQUIRED_CASES' "workflow eval runner enforces required cases"
require_contains ".agents/scripts/validate-local-skills.py" 'name.*must match folder' "local skill validator checks folder/name match"
require_contains ".agents/scripts/validate-local-skills.py" 'description is longer' "local skill validator checks description length"
require_contains ".agents/scripts/validate-local-skills.py" 'auxiliary docs do not belong' "local skill validator rejects auxiliary docs"
require_contains ".agents/scripts/validate-local-skills.py" 'strict-quality' "local skill validator supports strict quality mode"
require_contains ".agents/scripts/validate-local-skills.py" 'missing required section' "local skill validator checks required quality sections"
require_contains ".agents/scripts/skill-curator-report.py" 'human_needed' "skill curator report emits human-needed classifications"
require_contains ".agents/scripts/skill-curator-report.py" 'semantic_supply_chain_risk' "skill curator report tracks semantic supply-chain risk"
require_contains ".agents/scripts/validate-skill-curator-report.py" 'report-only' "skill curator report validator preserves report-only boundary"
require_contains ".agents/scripts/validate-skill-curator-report.py" 'auto_safe.*unsafe|unsafe.*auto_safe' "skill curator report validator rejects unsafe auto-safe actions"
require_contains ".agents/scripts/workflow-value-report.py" 'report_only' "workflow value report preserves report-only boundary"
require_contains ".agents/scripts/workflow-value-report.py" 'business_files_scanned' "workflow value report declares business source scan boundary"
require_contains ".agents/references/validator-map.md" 'workflow-value-report\.py' "validator map covers workflow value report"
require_contains ".agents/scripts/tooling-router.py" 'manifest\.json' "tooling-router writes run manifest"
require_contains ".agents/scripts/tooling-router.py" 'RUN_DISABLED_TOOL_CLASSES.*graphify|graphify.*RUN_DISABLED_TOOL_CLASSES' "tooling-router disables Graphify run mode"
require_contains ".agents/scripts/tooling-router.py" 'graph-code-query' "tooling-router supports structural index read-only query class"
require_contains ".agents/scripts/tooling-router.py" 'graph-code-index' "tooling-router disables structural index indexing class"
require_contains ".agents/scripts/run-workflow-evals.sh" 'codegraph-auto-watch-ran' "workflow eval runner checks CodeGraph no-watch"
require_contains ".agents/scripts/run-workflow-evals.sh" 'behavior-codegraph-query' "workflow eval runner checks configured read-only CodeGraph query"
require_contains ".agents/scripts/run-workflow-evals.sh" 'graph-code-query-policy-invalid' "workflow eval runner checks non-read-only CodeGraph query refusal"
require_contains ".agents/scripts/validate-workflow-trace-consistency.py" 'source_confirmed' "workflow trace validator checks CodeGraph source confirmation"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" '\*\*/\.codegraph/' "workflow overlay validator requires nested CodeGraph local exclude"
require_contains ".agents/scripts/validate-workflow-overlay-boundary.py" '\*\*/codegraph-out/' "workflow overlay validator requires nested CodeGraph output exclude"
require_contains ".agents/scripts/verify-hooks-runtime.sh" '--fail-on-duplicate-command-event' "hooks runtime supports duplicate strict mode"
require_contains ".agents/scripts/verify-hooks-runtime.sh" '--fail-on-broken' "hooks runtime supports broken strict mode"
require_contains ".agents/scripts/classify-worktree-dirty.py" 'SENSITIVE_MARKERS' "dirty classifier detects sensitive paths"
require_contains ".agents/scripts/classify-worktree-dirty.py" 'GENERATED_MARKERS' "dirty classifier detects generated artifacts"
require_contains ".agents/scripts/classify-worktree-dirty.py" 'staged-only' "dirty classifier supports staged-only push view"
require_contains ".agents/scripts/classify-worktree-dirty.py" 'context_summary' "dirty classifier provides context summary"
require_contains ".agents/scripts/classify-worktree-dirty.py" 'agent-state-or-archive' "dirty classifier separates archive state"
require_contains ".agents/scripts/capture-run-script.sh" 'sha256' "capture-run-script records sha256"
require_contains ".agents/scripts/archive-legacy-runs.sh" '--dry-run' "archive-legacy-runs supports dry-run"
require_contains ".agents/scripts/archive-legacy-runs.sh" '--manifest-only' "archive-legacy-runs supports manifest-only"
require_contains ".agents/scripts/archive-legacy-runs.sh" '--archive' "archive-legacy-runs supports archive mode"
require_contains ".agents/evals/case-20-lightweight-handoff-collaboration.md" 'Lightweight Handoff And Collaboration' "lightweight handoff collaboration eval exists"
require_contains ".agents/evals/case-20-lightweight-handoff-collaboration.md" '不创建独立 `SCM Manifest`' "eval prevents parallel SCM manifest"
require_contains ".agents/evals/case-20-lightweight-handoff-collaboration.md" '条件触发' "eval keeps new governance conditional"
require_contains ".agents/references/project-conventions.md" 'src/graphify-out/' "project conventions records Graphify output ignore policy"
if grep -Eq 'Source of truth: 待填写|git commit/tree hash' "$ROOT/.agents/references/project-conventions.md"; then
  pass "project conventions are starter template or record Graphify hash upgrade path"
else
  pass "project conventions are project-specific and preserved"
fi

if grep -Eq 'Source of truth: 待填写|Graphify Git Pollution' "$ROOT/.agents/references/common-pitfalls.md"; then
  pass "common pitfalls are starter template or record Graphify Git pollution"
else
  pass "common pitfalls are project-specific and preserved"
fi
require_contains ".graphifyignore" '^node_modules/' ".graphifyignore excludes dependencies"
require_contains ".graphifyignore" '^graphify-out/' ".graphifyignore excludes generated graph output"
require_contains ".graphifyignore" '^\.codegraph/' ".graphifyignore excludes CodeGraph local index"
require_contains ".graphifyignore" '^codegraph-out/' ".graphifyignore excludes CodeGraph output"
require_contains ".graphifyignore" '^\.agent-state/' ".graphifyignore excludes agent-state runtime files"
require_contains ".graphifyignore" '^\.agents/state/' ".graphifyignore excludes transient agent state"
require_contains ".graphifyignore" '^\.agents/runs/' ".graphifyignore excludes run evidence cache"
require_contains ".graphifyignore" '^\.env' ".graphifyignore excludes environment files"
require_contains ".rgignore" '^\*\*/graphify-out/\*\*' ".rgignore excludes graphify output"
require_contains ".rgignore" '^\*\*/\.codegraph/\*\*' ".rgignore excludes CodeGraph local index"
require_contains ".rgignore" '^\*\*/codegraph-out/\*\*' ".rgignore excludes CodeGraph output"
require_contains ".rgignore" '^\.agent-state/\*\*' ".rgignore excludes agent-state"
require_contains ".rgignore" '^\.agents/tasks/\*\*' ".rgignore excludes cold task archives"
require_contains ".rgignore" '^\*\.pem' ".rgignore excludes pem files"
require_contains ".geminiignore" '^\*\*/graphify-out/\*\*' ".geminiignore excludes graphify output"
require_contains ".geminiignore" '^\*\*/\.codegraph/\*\*' ".geminiignore excludes CodeGraph local index"
require_contains ".geminiignore" '^\.agent-state/\*\*' ".geminiignore excludes agent-state"
require_contains ".repomixignore" '^\*\*/graphify-out/\*\*' ".repomixignore excludes graphify output"
require_contains ".repomixignore" '^\*\*/\.codegraph/\*\*' ".repomixignore excludes CodeGraph local index"
require_contains ".aiderignore" '^\*\*/graphify-out/\*\*' ".aiderignore excludes graphify output"
require_contains ".aiderignore" '^\*\*/\.codegraph/\*\*' ".aiderignore excludes CodeGraph local index"
require_not_contains ".codex/hooks.json" 'graphify' "hooks do not auto-run Graphify"
require_not_contains ".codex/hooks.json" 'codegraph|graph-code|\.codegraph|watch' "hooks do not auto-run CodeGraph indexing or watch"
require_not_contains ".codex/hooks.json" 'markitdown|document-ingestion' "hooks do not auto-run document ingestion"
require_not_contains ".codex/hooks.json" 'tool-surface-budget-report' "hooks do not auto-run tool surface budget report"
require_not_contains ".codex/hooks.json" 'harness-benchmark-report' "hooks do not auto-run harness benchmark report"
require_not_contains ".codex/hooks.json" 'live-eval-profile-report' "hooks do not auto-run live eval profile report"
require_not_contains ".codex/hooks.json" 'workflow-value-report' "hooks do not auto-run workflow value report"
require_not_contains ".codex/hooks.json" 'held-out-manifest-report' "hooks do not auto-run held-out manifest report"
require_not_contains ".codex/hooks.json" 'create-task-archive' "hooks do not auto-run task archive helper"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'tool-surface-budget-report' "ship-check does not require tool surface budget report"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'harness-benchmark-report' "ship-check does not require harness benchmark report"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'live-eval-profile-report' "ship-check does not require live eval profile report"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'workflow-value-report' "ship-check does not require workflow value report"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'held-out-manifest-report' "ship-check does not require held-out manifest report"
require_not_contains ".agents/skills/ship-check/SKILL.md" 'create-task-archive' "ship-check does not auto-run task archive helper"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'tool-surface-budget-report' "closeout bundle does not require tool surface budget report"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'harness-benchmark-report' "closeout bundle does not require harness benchmark report"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'live-eval-profile-report' "closeout bundle does not require live eval profile report"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'held-out-manifest-report' "closeout bundle does not require held-out manifest report"
require_contains ".agents/scripts/validate-task-closeout.py" 'referenced_workflow_value_reports' "closeout only checks explicitly referenced workflow value reports"
require_not_contains ".agents/scripts/validate-task-closeout.py" 'create-task-archive' "closeout bundle does not auto-run task archive helper"
require_not_contains ".agents/scripts/verify-workflow-smoke-fast.sh" 'harness-benchmark-report|tool-surface-budget-report|live-eval-profile-report|workflow-value-report|held-out-manifest-report|create-task-archive' "fast smoke does not run optional P2 reports or archive helper"
require_contains ".agents/evals/benchmark/harness-benchmark-suite.v1.json" '"external_advisory_benchmarks"' "harness benchmark suite records external advisory catalog"
require_contains ".agents/evals/benchmark/harness-benchmark-suite.v1.json" '"skillsbench"' "external advisory catalog includes SkillsBench"
require_contains ".agents/evals/benchmark/harness-benchmark-suite.v1.json" '"swe-bench-verified"' "external advisory catalog includes SWE-bench Verified"
require_contains ".agents/evals/benchmark/harness-benchmark-suite.v1.json" '"terminal-bench"' "external advisory catalog includes Terminal-Bench"
require_contains ".agents/evals/benchmark/harness-benchmark-suite.v1.json" '"bfcl"' "external advisory catalog includes BFCL"
require_contains ".agents/scripts/harness-benchmark-report.py" 'external_advisory' "harness benchmark report summarizes external advisory catalog"
require_contains ".agents/evals/case-59-external-eval-advisory.md" 'Do not run external benchmark commands' "case 59 keeps external evals report-only"

sensitive_tmp=$(mktemp -d)
mkdir -p "$sensitive_tmp/.agent-state/flags"
if printf '{"tool_input":{"command":"sudo cat .env && git push --force"}}' | python3 "$ROOT/.agents/scripts/sensitive-command-guard.py" "$sensitive_tmp" >$SMOKE_TMP/sensitive-guard-warning.json; then
  if python3 - <<'PY' $SMOKE_TMP/sensitive-guard-warning.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert "systemMessage" in data
assert "sensitive-guard" in data["systemMessage"]
PY
  then
    pass "sensitive guard warns by default"
  else
    fail "sensitive guard warns by default"
  fi
else
  fail "sensitive guard warns by default"
fi

touch "$sensitive_tmp/.agent-state/flags/sensitive-guard-strict.enabled"
if printf '{"tool_input":{"command":"sudo cat .env && git push --force"}}' | python3 "$ROOT/.agents/scripts/sensitive-command-guard.py" "$sensitive_tmp" >$SMOKE_TMP/sensitive-guard-strict.json; then
  if python3 - <<'PY' $SMOKE_TMP/sensitive-guard-strict.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["decision"] == "block"
assert "sensitive-guard" in data["reason"]
PY
  then
    pass "sensitive guard blocks in strict mode"
  else
    fail "sensitive guard blocks in strict mode"
  fi
else
  fail "sensitive guard blocks in strict mode"
fi

if "$ROOT/.agents/scripts/graphify-refresh.sh" --dry-run . >$SMOKE_TMP/graphify-refresh-root.out 2>&1; then
  fail "graphify-refresh.sh must reject project root"
else
  pass "graphify-refresh.sh rejects project root"
fi

graphify_stale_tmp=$(mktemp -d)
mkdir -p "$graphify_stale_tmp/.agents/scripts" "$graphify_stale_tmp/.agents/references"
cp "$ROOT/.agents/scripts/graphify-stale-check.sh" "$graphify_stale_tmp/.agents/scripts/graphify-stale-check.sh"
cp "$ROOT/.agents/scripts/portable.sh" "$graphify_stale_tmp/.agents/scripts/portable.sh"
cat > "$graphify_stale_tmp/.agents/references/project-conventions.md" <<'EOF'
# Project Conventions

## Graphify policy
- 当前状态：disabled
EOF

if "$graphify_stale_tmp/.agents/scripts/graphify-stale-check.sh" --quiet; then
  pass "graphify-stale-check.sh skips disabled/missing projects"
else
  fail "graphify-stale-check.sh skips disabled/missing projects"
fi

if python3 "$ROOT/.agents/scripts/validate-local-skills.py" "$ROOT" >$SMOKE_TMP/validate-local-skills.out 2>&1; then
  pass "repo-local skill contract validates"
else
  fail "repo-local skill contract validates"
fi

if sh "$ROOT/.agents/scripts/validate-bootstrap.sh" "$ROOT" >$SMOKE_TMP/bootstrap-validate-warning.out 2>&1; then
  pass "bootstrap validate warning mode returns success"
else
  fail "bootstrap validate warning mode returns success"
fi

if sh "$ROOT/.agents/scripts/validate-bootstrap.sh" --strict "$ROOT" >$SMOKE_TMP/bootstrap-validate-strict.out 2>&1; then
  fail "bootstrap validate strict mode fails on template placeholders"
else
  pass "bootstrap validate strict mode fails on template placeholders"
fi

context_tmp=$(mktemp -d)
cp "$ROOT/AGENTS.md" "$context_tmp/AGENTS.md"
cp "$ROOT/code_review.md" "$context_tmp/code_review.md"
mkdir -p "$context_tmp/.agents/scripts" "$context_tmp/.agents/references" "$context_tmp/.agents/skills/ship-check"
cp -a "$ROOT/.agents/references/workflow" "$context_tmp/.agents/references/workflow"
cp "$ROOT/.agents/references/validator-map.md" "$context_tmp/.agents/references/validator-map.md"
cp "$ROOT/.agents/references/tooling-map.md" "$context_tmp/.agents/references/tooling-map.md"
cp "$ROOT/.agents/skills/ship-check/SKILL.md" "$context_tmp/.agents/skills/ship-check/SKILL.md"
cp "$ROOT/.agents/scripts/workflow_routing.py" "$context_tmp/.agents/scripts/workflow_routing.py"
cp "$ROOT/.agents/scripts/markdown_table.py" "$context_tmp/.agents/scripts/markdown_table.py"
cp "$ROOT/.agents/scripts/context-select.py" "$context_tmp/.agents/scripts/context-select.py"
cp "$ROOT/.agents/scripts/context_selection_contract.py" "$context_tmp/.agents/scripts/context_selection_contract.py"
cp "$ROOT/.agents/scripts/current_task_snapshot.py" "$context_tmp/.agents/scripts/current_task_snapshot.py"
cat > "$context_tmp/task_plan.md" <<'EOF'
# Task Plan

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | release |
| Impact Scope | external-system |
EOF
if python3 "$context_tmp/.agents/scripts/context-select.py" --root "$context_tmp" --prompt "release review external-system with history and codegraph impact" --format json >$SMOKE_TMP/context-select.json; then
  if python3 - <<'PY' $SMOKE_TMP/context-select.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
forbidden = " ".join(data["do_not_read_by_default"])
assert data["inputs"]["task_class"] == "release"
assert data["inputs"]["risk_tier"] == "release"
assert data["inputs"]["impact_scope"] == "external-system"
assert data["selector_kind"] == "workflow-reference"
assert data["code_context"] == "not-implemented"
assert "AGENTS.md" in must
assert ".agents/references/workflow/routing-planning.md" in must
assert ".agents/references/workflow/reviewer-governance.md" in conditional
assert ".agents/references/workflow/verification-evidence.md" in conditional
assert data["unresolved_required"] == []
assert data["budget"]["initial_status"] == "within-budget"
assert data["budget"]["forecast_total_estimate"] > data["budget"]["budget_tokens"]
assert data["budget"]["forecast_status"] == "over-budget"
assert data["budget"]["measurement_status"] == "inferred"
assert "code_review.md" in conditional
assert ".agents/skills/ship-check/SKILL.md" in conditional
assert ".agents/references/tooling-map.md" in conditional
assert ".agent-state/** raw logs" in forbidden
assert ".agents/tasks/** full archives" in forbidden
assert ".codegraph/**" in forbidden
assert data["not_a_gate"] is True
assert data["not_a_runner"] is True
PY
  then
    pass "context-select produces bounded read plan"
  else
    fail "context-select produces bounded read plan"
  fi
else
  fail "context-select produces bounded read plan"
fi

if python3 "$context_tmp/.agents/scripts/context-select.py" --root "$context_tmp" --task-class fast --prompt "rename one variable" --format json >$SMOKE_TMP/context-select-fast.json; then
  if python3 - <<'PY' $SMOKE_TMP/context-select-fast.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
assert data["inputs"]["task_class"] == "fast"
assert data["inputs"]["risk_tier"] == "low"
assert data["inputs"]["impact_scope"] == "visible"
assert data["inputs"]["used_active_task_routing"] is False
assert data["budget"]["initial_status"] == "within-budget"
assert data["budget"]["forecast_status"] == "within-budget"
assert "AGENTS.md" in must
assert ".agents/references/workflow-details.md" not in must
assert "code_review.md" not in conditional
assert ".agents/skills/ship-check/SKILL.md" not in conditional
PY
  then
    pass "context-select keeps fast path bounded despite stale task_plan"
  else
    fail "context-select keeps fast path bounded despite stale task_plan"
  fi
else
  fail "context-select keeps fast path bounded despite stale task_plan"
fi

if python3 "$context_tmp/.agents/scripts/context-select.py" --root "$context_tmp" --prompt "修复部署文档错别字和 subscription plan label" --format json >$SMOKE_TMP/context-select-doc-only.json; then
  if python3 - <<'PY' $SMOKE_TMP/context-select-doc-only.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
must = {item["path"] for item in data["must_read"]}
conditional = {item["path"] for item in data["conditional_read"]}
assert data["inputs"]["task_class"] == "fast"
assert data["inputs"]["risk_tier"] == "low"
assert data["inputs"]["impact_scope"] == "visible"
assert data["budget"]["forecast_status"] == "within-budget"
assert ".agents/references/workflow-details.md" not in must
assert ".agents/skills/ship-check/SKILL.md" not in conditional
assert ".agents/skills/planning-with-files/SKILL.md" not in conditional
PY
  then
    pass "context-select does not upgrade doc-only deploy wording"
  else
    fail "context-select does not upgrade doc-only deploy wording"
  fi
else
  fail "context-select does not upgrade doc-only deploy wording"
fi

tooling_tmp=$(mktemp -d)
mkdir -p "$tooling_tmp/.agents/references" "$tooling_tmp/.agents/scripts"
cp "$ROOT/.agents/scripts/workflow_routing.py" "$tooling_tmp/.agents/scripts/workflow_routing.py"
cp "$ROOT/.agents/scripts/tooling-router.py" "$tooling_tmp/.agents/scripts/tooling-router.py"
cp "$ROOT/.agents/scripts/markdown_table.py" "$tooling_tmp/.agents/scripts/markdown_table.py"
cat > "$tooling_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Traceability
- Task ID：task_smoke

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| 权限 / 认证 / 安全敏感 | focused test | secret-scan / sast | login QA | block | tooling-router |
| 外部资料摄取 | artifact review | markitdown | fact check | warn | tooling-router |
EOF
cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Notes |
|---|---|---|---|---|---|---|---|
| secret-scan | fake-secret | required | security check | printf secret-ok | block | security | test |
| sast | fake-sast | available | security check | printf sast-ok | warn | security | test |
| document-convert | fake-doc-convert | available | document conversion | printf doc-ok | warn | docs | test |
| semantic-search | fake-disabled | disabled | refactor | printf disabled | none | platform | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode plan --format json >$SMOKE_TMP/tooling-router-plan.json; then
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-plan.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
tools = {item["tool"] for item in data["selected"]}
assert {"fake-secret", "fake-sast", "fake-doc-convert"} <= tools
assert "fake-disabled" not in tools
PY
  then
    pass "tooling-router plans selected tools"
  else
    fail "tooling-router plans selected tools"
  fi
else
  fail "tooling-router plans selected tools"
fi

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_smoke --trace-id trace_smoke >$SMOKE_TMP/tooling-router-run.json; then
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-run.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 0
assert data["ids"]["task_id"] == "task_smoke"
assert data["ids"]["run_id"] == "run_smoke"
assert data["ids"]["trace_id"] == "trace_smoke"
assert all(item["status"] == "passed" for item in data["results"])
artifact = root / data["artifact"]
assert artifact.exists()
assert data["artifact"].startswith(".agent-state/runs/run_smoke/")
manifest = root / data["run_manifest"]
assert manifest.exists()
assert data["run_manifest"].startswith(".agent-state/runs/run_smoke/")
manifest_data = json.load(open(manifest, encoding="utf-8"))
assert manifest_data["ids"]["run_id"] == "run_smoke"
assert data["artifact"] in manifest_data["artifacts"]
artifact_data = json.load(open(artifact, encoding="utf-8"))
assert artifact_data["ids"]["run_id"] == "run_smoke"
PY
  then
    pass "tooling-router runs configured tools and writes evidence"
  else
    fail "tooling-router runs configured tools and writes evidence"
  fi
else
  fail "tooling-router runs configured tools and writes evidence"
fi

cat > "$tooling_tmp/task_plan.md" <<'EOF'
# Task Plan

## Risk Tier
- Tier：high

## Traceability
- Task ID：task_smoke

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| secret boundary | focused test | secret-scan | login QA | block | tooling-router |
EOF

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | approval-secret | required | security check | printf should-not-run | block | security | required | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_approval >$SMOKE_TMP/tooling-router-approval.json; then
  fail "tooling-router requires approval before running protected tools"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-approval.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 3
assert data["approval_required"][0]["action"] == "approval-required"
assert not data.get("results")
assert data["artifact"].startswith(".agent-state/runs/run_approval/")
assert (root / data["artifact"]).exists()
assert (root / data["run_manifest"]).exists()
PY
  then
    pass "tooling-router requires approval before running protected tools"
  else
    fail "tooling-router requires approval before running protected tools"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Notes |
|---|---|---|---|---|---|---|---|
| secret-scan | fake-secret | required | security check | ./fail-tool.sh | block | security | test |
EOF
cat > "$tooling_tmp/fail-tool.sh" <<'EOF'
#!/usr/bin/env sh
exit 7
EOF
chmod +x "$tooling_tmp/fail-tool.sh"

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json >$SMOKE_TMP/tooling-router-block.json; then
  fail "tooling-router blocks failed block tool"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-block.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] != 0
assert data["results"][0]["status"] == "failed"
PY
  then
    pass "tooling-router blocks failed block tool"
  else
    fail "tooling-router blocks failed block tool"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Notes |
|---|---|---|---|---|---|---|---|
| secret-scan | fake-secret | required | security check | 待填写 | block | 待填写 | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode validate --format json >$SMOKE_TMP/tooling-router-validate.json; then
  fail "tooling-router validates block tool configuration"
else
  pass "tooling-router validates block tool configuration"
fi

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_unconfigured >$SMOKE_TMP/tooling-router-unconfigured-run.json; then
  fail "tooling-router run blocks unconfigured required/block tools"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-unconfigured-run.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["run_blockers"]
assert not data.get("results")
assert (root / data["run_manifest"]).exists()
PY
  then
    pass "tooling-router run blocks unconfigured required/block tools"
  else
    fail "tooling-router run blocks unconfigured required/block tools"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | shell-injection-secret | required | security check | printf safe; touch shell-injection-ran | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_shell_injection >$SMOKE_TMP/tooling-router-shell-injection.json; then
  fail "tooling-router rejects shell metacharacter commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-shell-injection.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["run_blockers"]
selected = data["selected"][0]
assert selected["action"] == "configure"
assert selected["reason"] == "unsafe-command"
assert not data.get("results")
assert not (root / "shell-injection-ran").exists()
PY
  then
    pass "tooling-router rejects shell metacharacter commands"
  else
    fail "tooling-router rejects shell metacharacter commands"
  fi
fi

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --approved --run-id run_shell_injection_approved >$SMOKE_TMP/tooling-router-shell-injection-approved.json; then
  fail "tooling-router approval cannot bypass unsafe commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-shell-injection-approved.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["run_blockers"]
assert data["selected"][0]["reason"] == "unsafe-command"
assert not (root / "shell-injection-ran").exists()
PY
  then
    pass "tooling-router approval cannot bypass unsafe commands"
  else
    fail "tooling-router approval cannot bypass unsafe commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | shell-reentry-secret | required | security check | bash -lc 'touch shell-reentry-ran' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_shell_reentry >$SMOKE_TMP/tooling-router-shell-reentry.json; then
  fail "tooling-router rejects shell re-entry commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-shell-reentry.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert not (root / "shell-reentry-ran").exists()
PY
  then
    pass "tooling-router rejects shell re-entry commands"
  else
    fail "tooling-router rejects shell re-entry commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | env-shell-reentry-secret | required | security check | env bash -c 'touch env-shell-reentry-ran' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_env_shell_reentry >$SMOKE_TMP/tooling-router-env-shell-reentry.json; then
  fail "tooling-router rejects env shell re-entry commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-env-shell-reentry.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert not (root / "env-shell-reentry-ran").exists()
PY
  then
    pass "tooling-router rejects env shell re-entry commands"
  else
    fail "tooling-router rejects env shell re-entry commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | env-s-shell-reentry-secret | required | security check | env -S 'bash -c "touch env-s-shell-reentry-ran"' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_env_s_shell_reentry >$SMOKE_TMP/tooling-router-env-s-shell-reentry.json; then
  fail "tooling-router rejects env -S shell re-entry commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-env-s-shell-reentry.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert not (root / "env-s-shell-reentry-ran").exists()
PY
  then
    pass "tooling-router rejects env -S shell re-entry commands"
  else
    fail "tooling-router rejects env -S shell re-entry commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | wrapper-shell-reentry-secret | required | security check | timeout 5 bash -c 'touch wrapper-shell-reentry-ran' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_wrapper_shell_reentry >$SMOKE_TMP/tooling-router-wrapper-shell-reentry.json; then
  fail "tooling-router rejects wrapper shell re-entry commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-wrapper-shell-reentry.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert not (root / "wrapper-shell-reentry-ran").exists()
PY
  then
    pass "tooling-router rejects wrapper shell re-entry commands"
  else
    fail "tooling-router rejects wrapper shell re-entry commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | nested-env-shell-reentry-secret | required | security check | timeout 5 env -S 'bash -c "touch nested-env-shell-reentry-ran"' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_nested_env_shell_reentry >$SMOKE_TMP/tooling-router-nested-env-shell-reentry.json; then
  fail "tooling-router rejects nested env shell re-entry commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-nested-env-shell-reentry.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "shell-reentry"
assert not (root / "nested-env-shell-reentry-ran").exists()
PY
  then
    pass "tooling-router rejects nested env shell re-entry commands"
  else
    fail "tooling-router rejects nested env shell re-entry commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
| not-a-separator |
| secret-scan | invalid-separator-secret | required | security check | printf should-not-run | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_invalid_separator >$SMOKE_TMP/tooling-router-invalid-separator.json; then
  fail "tooling-router fails closed on invalid Tool Registry separator"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-invalid-separator.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["parse_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
  then
    pass "tooling-router fails closed on invalid Tool Registry separator"
  else
    fail "tooling-router fails closed on invalid Tool Registry separator"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool clazz | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | missing-column-secret | required | security check | printf should-not-run | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_missing_registry_column >$SMOKE_TMP/tooling-router-missing-registry-column.json; then
  fail "tooling-router fails closed on missing Tool Registry required columns"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-missing-registry-column.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["parse_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
  then
    pass "tooling-router fails closed on missing Tool Registry required columns"
  else
    fail "tooling-router fails closed on missing Tool Registry required columns"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dependency-scan | dependency-only | required | dependency check | printf should-not-run | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_missing_registry_coverage >$SMOKE_TMP/tooling-router-missing-registry-coverage.json; then
  fail "tooling-router fails closed when required classes have no registry rows"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-missing-registry-coverage.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["selection_errors"]
assert data["run_blockers"]
assert not data.get("results")
PY
  then
    pass "tooling-router fails closed when required classes have no registry rows"
  else
    fail "tooling-router fails closed when required classes have no registry rows"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | python-inline-secret | required | security check | python3 -c 'open("python-inline-ran","w").write("x")' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_python_inline >$SMOKE_TMP/tooling-router-python-inline.json; then
  fail "tooling-router rejects interpreter inline eval commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-python-inline.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "python-inline-ran").exists()
PY
  then
    pass "tooling-router rejects interpreter inline eval commands"
  else
    fail "tooling-router rejects interpreter inline eval commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | node-inline-secret | required | security check | node -e 'require("fs").writeFileSync("node-inline-ran","x")' | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_node_inline >$SMOKE_TMP/tooling-router-node-inline.json; then
  fail "tooling-router rejects node inline eval commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-node-inline.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "node-inline-ran").exists()
PY
  then
    pass "tooling-router rejects node inline eval commands"
  else
    fail "tooling-router rejects node inline eval commands"
  fi
fi

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --approved --run-id run_node_inline_approved >$SMOKE_TMP/tooling-router-node-inline-approved.json; then
  fail "tooling-router approval cannot bypass node inline eval commands"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-node-inline-approved.json "$tooling_tmp"
import json, sys
from pathlib import Path
data = json.load(open(sys.argv[1], encoding="utf-8"))
root = Path(sys.argv[2])
assert data["exit_code"] == 4
assert data["selected"][0]["reason"] == "unsafe-command"
assert data["selected"][0]["command_error"] == "inline-eval"
assert data["run_blockers"]
assert not (root / "node-inline-ran").exists()
PY
  then
    pass "tooling-router approval cannot bypass node inline eval commands"
  else
    fail "tooling-router approval cannot bypass node inline eval commands"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | approval-policy-invalid-secret | required | security check | printf should-not-run | block | security | none | local | repo-write | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --approved --run-id run_approval_policy_invalid >$SMOKE_TMP/tooling-router-approval-policy-invalid.json; then
  fail "tooling-router approval cannot bypass high-permission Approval misconfiguration"
else
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-approval-policy-invalid.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 4
assert data["selected"][0]["action"] == "configure"
assert data["selected"][0]["reason"] == "approval-policy-invalid"
assert data["run_blockers"]
assert not data.get("results")
PY
  then
    pass "tooling-router approval cannot bypass high-permission Approval misconfiguration"
  else
    fail "tooling-router approval cannot bypass high-permission Approval misconfiguration"
  fi
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Auxiliary Notes
| Name | Notes |
|---|---|
| malformed | aux | extra |

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Approval | Sandbox | Write scope | Network | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| secret-scan | valid-registry-after-aux | required | security check | printf registry-ok | block | security | none | local | read-only | none | test |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode run --format json --run-id run_aux_malformed >$SMOKE_TMP/tooling-router-aux-malformed.json; then
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-aux-malformed.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["exit_code"] == 0
assert data["results"][0]["stdout"] == "registry-ok"
assert not data.get("parse_errors")
PY
  then
    pass "tooling-router ignores malformed non-registry tables"
  else
    fail "tooling-router ignores malformed non-registry tables"
  fi
else
  fail "tooling-router ignores malformed non-registry tables"
fi

cat > "$tooling_tmp/.agents/references/tooling-map.md" <<'EOF'
# Tooling Map

## Tool Registry
| Tool class | Tool | Status | Trigger | Command | Blocking policy | Owner | Notes |
|---|---|---|---|---|---|---|---|
| secret-scan | legacy-secret | disabled / trial / available / required | security check | 待填写 | none / warn / block | 待填写 | legacy placeholder |
EOF

if python3 "$tooling_tmp/.agents/scripts/tooling-router.py" --root "$tooling_tmp" --mode plan --format json >$SMOKE_TMP/tooling-router-legacy-placeholder.json; then
  if python3 - <<'PY' $SMOKE_TMP/tooling-router-legacy-placeholder.json
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
assert data["validation_issues"] == []
selected = data["selected"]
assert selected and selected[0]["status"] == "disabled"
assert selected[0]["blocking_policy"] == "none"
assert selected[0]["action"] == "skip"
PY
  then
    pass "tooling-router treats legacy placeholders as safe disabled candidates"
  else
    fail "tooling-router treats legacy placeholders as safe disabled candidates"
  fi
else
  fail "tooling-router treats legacy placeholders as safe disabled candidates"
fi

}

printf 'layer package-contract: start\n'
run_package_contract
if [[ "$FAILURES" -eq 0 ]]; then
  printf 'layer package-contract: pass\n'
else
  printf 'layer package-contract: fail\n' >&2
fi

if [[ "$FAILURES" -gt 0 ]]; then
  printf '\nSmoke failed: %d failure(s)\n' "$FAILURES" >&2
  exit 1
fi

printf '\nSmoke passed\n'
