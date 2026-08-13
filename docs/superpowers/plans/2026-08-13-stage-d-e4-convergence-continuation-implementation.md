# Stage-D e4 Convergence Continuation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the reviewed Stage-D e4 source qualification, publication, Task12 release, one Canary and at most
40 Screen shadow calls under a finite review budget, then stop without inferring any later phase.

**Architecture:** One linear C0→CS→C1–C11 authority chain replaces the unexecuted tails of earlier plans. CS first
adds and reviews the non-injectable e4 Screen candidate with fake-only local TDD; C1 then freezes that reviewed source
before Task9 switches selectors. Each milestone freezes one exact acceptance packet, receives R0 plus at most R1/R2,
and either closes, narrows into a newly named milestone, or blocks; local source/evidence work closes before any
separately authorized external effect.

**Tech Stack:** Python 3 standard library, `unittest`, Git object plumbing, Bash, canonical JSON, SHA-256, repository
workflow validators and existing Stage-D Authority/ledger interfaces.

**Spec:** `docs/superpowers/specs/2026-08-13-stage-d-e4-live-screen-execution-closure-design.md`, which amends
`docs/superpowers/specs/2026-08-13-stage-d-e4-convergence-continuation-design.md`

## Global Constraints

- Current plan base is approved Screen-closure design commit
  `39f8ff8487333ddfc5837541d8b15b1cc56f7ba4` / tree
  `d4c70198ea111c528f12f6ff6b8c5175152bb3e2`; the reviewed plan commit produced by Task 0 becomes the CS scope base.
- Behavior remains governed by the pre-switch restoration design plus the reviewed Task12P and Screen Shadow specs,
  with only the approved live Screen execution-closure amendment implemented by CS.
- Milestones are strictly C0→CS→C1→C2→C3→C4→C5→C6→C7→C8→C9→C10→C11. No later milestone starts early.
- Each milestone has R0, at most R1 and R2, and no fix3. R2 failure requires a new narrower milestone or BLOCKED.
- A finding blocks only when it cites an approved requirement or proves a concrete correctness/security defect.
  Duplicate root causes verify closure; wording/history/tooling debt does not restart implementation.
- All persistent repository edits use `apply_patch`. Generated canonical one-line JSON is installed by a generated
  custom patch passed to `apply_patch`; old candidate artifacts and logs are never seeds or PASS substitutes.
- No branch, worktree, dependency, Codex Home overlay or real business project is created or modified.
- Root `task_plan.md`, `findings.md`, `progress.md` remain below 36,000 bytes and strict traceability remains 17/17/17.
- Network, push, host, Authority, socket, provider/model, Canary, Screen, sudo and deletion counters stay zero through
  C4. C5/C8/C9/C10/C11 each requires a fresh exact user authorization naming target, action and immutable input.
- Heavy full discovery runs once for a candidate executable/oracle byte identity. It repeats only after those bytes,
  the parser or the bound tree changes; docs-only updates reuse the frozen packet.
- Every packet lives under ignored
  `.superpowers/sdd/2026-08-13-stage-d-e4-convergence-continuation/<milestone>/<round>/` and contains
  `manifest.json`, `commands.json`, `raw/`, `scope.txt`, `effects.json`, `SHA256SUMS`, `report.md`.
- Every unittest parser requires exactly one `Ran` line, exactly one terminal summary, exact exit/count/skip, separate
  exact FAIL and ERROR FQN sets, and no forbidden import/fixture/environment traceback.
- Every required gate below is normative only when its fenced command records `cwd=/home/lsy/code/codex-workflow`,
  `LC_ALL=C`, `TZ=UTC`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONHASHSEED=0`, its literal argv, raw/result/exit paths and
  parser assertions in that milestone's `commands.json`. Prose is never an executable substitute.
- Rejected commit `618b8c5b334c8691ace912bd26bda08554ee94e3` is non-ancestor historical root-cause evidence only. It consumes no CS/C1
  review round and supplies no test, implementation, artifact or PASS input.
- Commit subjects are exact. Each milestone verifies sole parent, exact changed paths, modes/types, protected-zero and
  clean tracked/index state before claiming completion.

### Shared shell preflight

At the beginning of every local milestone after C0, create no tracked helper. Run this block in the current shell and
keep the resolved values in the packet report. C0 uses its exact-four dirty-scope preflight instead of the clean-tree
assertion because the plan itself is the pending change:

```bash
set -euo pipefail
repo_root="$(git rev-parse --show-toplevel)"
test "$repo_root" = "/home/lsy/code/codex-workflow"
cd "$repo_root"
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain=v1 --untracked-files=no)"
export LC_ALL=C TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
packet_root="$repo_root/.superpowers/sdd/2026-08-13-stage-d-e4-convergence-continuation"
mkdir -p "$packet_root"
require_pair() {
  test "$#" -eq 2
  test "${#1}" -eq 40
  test "${#2}" -eq 40
  test "$(git rev-parse "$1^{tree}")" = "$2"
}
parse_unittest() {
  python3 - "$@" <<'PY'
from collections import Counter
from pathlib import Path
import re, sys
log, exit_file, expected_exit, expected_count, summary, fail_csv, error_csv = sys.argv[1:]
text = Path(log).read_text(encoding="utf-8")
assert int(Path(exit_file).read_text(encoding="ascii")) == int(expected_exit)
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, flags=re.MULTILINE) == [expected_count]
terminal = re.findall(r"^(?:OK(?: \(skipped=[0-9]+\))?|FAILED \(.+\))$", text, flags=re.MULTILINE)
assert terminal == [summary], terminal
headers = re.findall(r"^(FAIL|ERROR): [^(]+ \(([^)]+)\)(?: .*)?$", text, flags=re.MULTILINE)
assert Counter(fqn for kind, fqn in headers if kind == "FAIL") == Counter(filter(None, fail_csv.split(",")))
assert Counter(fqn for kind, fqn in headers if kind == "ERROR") == Counter(filter(None, error_csv.split(",")))
for forbidden in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
    assert forbidden not in text, forbidden
print(f"parsed {log}: {expected_count} {summary}")
PY
}
```

---

### Task 0 (C0): Commit and review the amended sole operational plan

**Files:**

- Create: `docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Test: repository traceability, authorization, migration, root-state and exact-scope validators

**Interfaces:**

- Consumes: user-approved Screen-closure design commit
  `39f8ff8487333ddfc5837541d8b15b1cc56f7ba4` / tree
  `d4c70198ea111c528f12f6ff6b8c5175152bb3e2`.
- Produces: reviewed `CONVERGENCE_PLAN_COMMIT/TREE`, the sole CS direct parent and operational authority.

- [ ] **Step 1: Prove plan-only scope before commit**

```bash
test "$(git rev-parse HEAD)" = 39f8ff8487333ddfc5837541d8b15b1cc56f7ba4
actual="$({ git diff --name-only; git ls-files --others --exclude-standard; } | LC_ALL=C sort -u)"
expected=$'docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md\nfindings.md\nprogress.md\ntask_plan.md'
test "$actual" = "$expected"
git diff --quiet HEAD -- tools/ghb_phase1b docs/evidence docs/superpowers/evidence \
  docs/superpowers/scripts starter-pack experiments/generic-harness-benchmark
git diff --check
wc -c task_plan.md findings.md progress.md
```

Expected: exact four docs paths, protected-zero, each root file below 36,000 bytes.

- [ ] **Step 2: Run the combined docs gate once**

```bash
round_dir="$packet_root/C0/R1"
mkdir -p "$round_dir/raw"
python3 - docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md \
  >"$round_dir/raw/bash-fences.log" <<'PY'
from pathlib import Path
import re, subprocess, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
blocks = re.findall(r"^```bash\n(.*?)^```$", text, flags=re.MULTILINE | re.DOTALL)
assert blocks
for index, block in enumerate(blocks, 1):
    result = subprocess.run(["bash", "-n"], input=block.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        raise SystemExit(f"bash fence {index} failed:\n{result.stdout.decode()}")
print(f"bash fences={len(blocks)} syntax=PASS")
PY
python3 starter-pack/project/.agents/scripts/validate-traceability.py \
  --root . --strict-trigger --format json >"$round_dir/raw/traceability.json"
python3 starter-pack/project/.agents/scripts/validate-review-authorization.py \
  --root . --strict-trigger --format json >"$round_dir/raw/review-authorization.json"
python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py \
  --root . --strict-trigger --format json >"$round_dir/raw/reviewer-assessment.json"
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json >"$round_dir/raw/active-migration.json"
starter-pack/scripts/verify-workflow-self-check.sh --root-state >"$round_dir/raw/root-state.log" 2>&1
grep -Fqx 'Workflow source self-check passed' "$round_dir/raw/root-state.log"
python3 - "$round_dir/commands.json" <<'PY'
from pathlib import Path
import json, sys
plan = "docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md"
value = {
    "record_type": "stage_d_e4_c0_r1_command_manifest_v1",
    "schema_version": 1,
    "cwd": "/home/lsy/code/codex-workflow",
    "environment": {
        "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0", "TZ": "UTC",
    },
    "commands": [
        {"name": "bash-fences", "argv": ["python3", "-", plan]},
        {"name": "traceability", "argv": ["python3", "starter-pack/project/.agents/scripts/validate-traceability.py", "--root", ".", "--strict-trigger", "--format", "json"]},
        {"name": "review-authorization", "argv": ["python3", "starter-pack/project/.agents/scripts/validate-review-authorization.py", "--root", ".", "--strict-trigger", "--format", "json"]},
        {"name": "reviewer-assessment", "argv": ["python3", "starter-pack/project/.agents/scripts/validate-reviewer-assessment.py", "--root", ".", "--strict-trigger", "--format", "json"]},
        {"name": "active-migration", "argv": ["python3", "starter-pack/project/.agents/scripts/validate-active-task-migration.py", "--root", ".", "--require-existing-artifacts", "--format", "json"]},
        {"name": "root-state", "argv": ["starter-pack/scripts/verify-workflow-self-check.sh", "--root-state"]},
    ],
}
Path(sys.argv[1]).write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
PY
```

Expected: all exit 0, traceability exact 17/17/17, snapshot `complete/design`, final line
`Workflow source self-check passed`; legacy archive warnings are recorded debt only.

- [ ] **Step 3: Commit exact four and freeze the review packet**

```bash
git add -- docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md \
  task_plan.md findings.md progress.md
git commit -m "docs(stage-d): amend convergent continuation plan"
test "$(git rev-parse HEAD^)" = 39f8ff8487333ddfc5837541d8b15b1cc56f7ba4
test "$(git log -1 --format=%s)" = "docs(stage-d): amend convergent continuation plan"
test "$(git diff-tree --no-commit-id --name-only -r HEAD | LC_ALL=C sort)" = "$expected"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
CONVERGENCE_PLAN_COMMIT="$(git rev-parse HEAD)"
CONVERGENCE_PLAN_TREE="$(git rev-parse HEAD^{tree})"
```

The immutable C0 R0 packet binds rejected candidate `80369f295e62af80c1cad049ab2518e56328ab10`, verdict
Plan/Quality FAIL and `0/5/2`; retain its `SHA256SUMS` unchanged. Commit the exact-four R1 successor above and populate
C0 R1 with every literal argv (including the Bash-fence parser), `commands.json`, raw output, both approved spec
SHA-256 values, plan SHA-256, commit/tree/parent/scope and zero effect counters. A fresh no-context Spec/Plan/Quality
review must return Critical/High/Medium `0/0/0`. Only that disposition sets `CONVERGENCE_PLAN_COMMIT/TREE` as reviewed
and authorizes CS R0; any remaining accepted finding consumes R2, and R2 failure narrows or blocks without executable
edits.

---

### Task 1 (CS): Close the real e4 Screen execution interface locally

**Files:**

- Modify production: `tools/ghb_phase1b/adapter.py`, `tools/ghb_phase1b/coordinator.py`,
  `tools/ghb_phase1b/g10_wiring.py`, `tools/ghb_phase1b/transport_canary.py`
- Create test: `tools/ghb_phase1b/tests/test_e4_screen_execution.py`
- Modify status: `task_plan.md`, `findings.md`, `progress.md`
- Do not modify any tracked artifact, Task9 generator, public selector assignment, starter-pack or benchmark byte

**Interfaces:**

- Consumes: reviewed `CONVERGENCE_PLAN_COMMIT/TREE` as sole parent, approved Screen-closure design commit
  `39f8ff8487333ddfc5837541d8b15b1cc56f7ba4`, existing sealed `E4PhasePermit`, V3 egress binding, execution-ledger
  and fixed G10 projection/evaluator contracts.
- Produces: reviewed `CS_REVIEWED_COMMIT/TREE`, exact-eight commit subject
  `feat(stage-d): close e4 screen execution`; public `run_screen` remains historical/e3 until C3.

- [ ] **Step 1: Create the exact one-file tests-only RED delta**

Create `test_e4_screen_execution.py` with one `E4ScreenExecutionTests` class and exactly these ten methods in this
order:

```python
TEST_METHODS = (
    "test_fixed_screen_projection_and_evaluator_are_value_functions",
    "test_fixed_screen_wiring_rejects_source_commit_task_and_arm_drift",
    "test_phase_neutral_adapter_runs_bound_screen_attempt",
    "test_phase_neutral_adapter_rejects_forged_phase_ordinal_call_index_and_evidence",
    "test_candidate_signature_exposes_no_behavior_injection",
    "test_candidate_persists_fake_pass_and_commits_exact_attempt",
    "test_candidate_records_fail_inconclusive_and_started_failure_without_retry",
    "test_candidate_commits_pre_popen_failure_without_count_or_internal_replacement",
    "test_recovery_rebuilds_only_missing_postcommit_report_and_receipt",
    "test_canary_runner_remains_phase_canary_ordinal_one_and_schema_compatible",
)
```

Import the four production modules, not the future symbols directly, so the module remains loadable on the RED tree.
Use this exact presence helper at the first load-bearing line of methods 1, 2 and 5–9:

```python
def _required_callable(test: unittest.TestCase, module: object, name: str):
    value = getattr(module, name, None)
    test.assertTrue(callable(value), f"required callable missing: {name}")
    return value
```

Copy the existing exact JSON packet/permit/ledger construction from `test_transport_canary.py` into a local
`_screen_fixture`, changing only phase to `screen`, generation prior count to 1, ordered 40-slot schedule, derived
trial id `screen-{attempt_ordinal:02d}-{task_id}-{arm}`, and evidence call index equal to attempt ordinal. Do not import
helpers from another test module. Instantiate exact `CommandAdapter`; patch only its class method
`_run_e4_authorized` for fake positive/negative results. The fake positive side effect must persist one genuine V3
guard receipt with `build_e4_guard_receipt_v3`/`persist_egress_receipt_v3`; it may not call `_run_core`, `Popen`, a
socket, provider or model.

Methods 1–3 and 5–9 are the eight intended RED witnesses. Method 4 is an already-GREEN security control proving
forged bindings cannot reach `_run_core`; method 10 is an already-GREEN Canary compatibility control. Freeze these
exact forbidden candidate parameters in method 5:

```python
forbidden = {
    "authorization_phase", "slot_id", "task_id", "arm", "repeat", "call_index",
    "attempt_ordinal", "schedule_digest", "decision_contract", "prompt",
    "projection_factory", "evaluation_factory", "parser", "verifier", "receipt_digest",
}
signature = inspect.signature(candidate)
self.assertTrue(candidate_name.endswith("_candidate_v1"))
self.assertTrue(all(item.kind is inspect.Parameter.KEYWORD_ONLY for item in signature.parameters.values()))
self.assertFalse(forbidden & set(signature.parameters))
```

Before running RED require changed paths exactly the new test, production/artifact/root3 zero, and no untracked helper.

- [ ] **Step 2: Run and parse the exact ten-method RED**

```bash
round_dir="$packet_root/CS/R0"
mkdir -p "$round_dir/raw"
cs_fqns=(
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_fixed_screen_projection_and_evaluator_are_value_functions
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_fixed_screen_wiring_rejects_source_commit_task_and_arm_drift
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_phase_neutral_adapter_runs_bound_screen_attempt
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_phase_neutral_adapter_rejects_forged_phase_ordinal_call_index_and_evidence
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_candidate_signature_exposes_no_behavior_injection
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_candidate_persists_fake_pass_and_commits_exact_attempt
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_candidate_records_fail_inconclusive_and_started_failure_without_retry
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_candidate_commits_pre_popen_failure_without_count_or_internal_replacement
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_recovery_rebuilds_only_missing_postcommit_report_and_receipt
  tools.ghb_phase1b.tests.test_e4_screen_execution.E4ScreenExecutionTests.test_canary_runner_remains_phase_canary_ordinal_one_and_schema_compatible
)
set +e
python3 -m unittest "${cs_fqns[@]}" >"$round_dir/raw/red.log" 2>&1
red_exit=$?
set -e
printf '%s\n' "$red_exit" >"$round_dir/raw/red.exit"
python3 - "$round_dir/raw/red.log" "$round_dir/raw/red.exit" "${cs_fqns[@]}" <<'PY'
from collections import Counter
from pathlib import Path
import re, sys
log, exit_file, *fqns = sys.argv[1:]
text = Path(log).read_text(encoding="utf-8")
assert Path(exit_file).read_text().strip() == "1"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["10"]
assert re.findall(r"^FAILED \(.+\)$", text, re.MULTILINE) == ["FAILED (failures=8)"]
headers = re.findall(r"^(FAIL|ERROR): [^(]+ \(([^)]+)\)$", text, re.MULTILINE)
expected_fail = [fqns[index] for index in (0, 1, 2, 4, 5, 6, 7, 8)]
assert Counter(headers) == Counter(("FAIL", item) for item in expected_fail)
assert not re.search(r"^ERROR: ", text, re.MULTILINE)
for name in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
    assert name not in text
print("CS exact 10 / 8F / 0E RED parser PASS")
PY
```

Expected: exit 1, `Ran 10`, exact eight FAIL FQNs, no ERROR/skip/import/fixture/environment failure. Hash the raw and
exit file. Production, root3, Task8.8/9 artifacts, generator, starter-pack and benchmark are byte-identical to the
reviewed plan tree before Step 3.

- [ ] **Step 3: Implement fixed source-bound wiring and phase-neutral sealed adapter validation**

In `g10_wiring.py`, add the exact two value-returning interfaces; both call `_bind_runner_import_root` on the sole
derived benchmark path, require `git rev-parse HEAD`/clean benchmark bytes bound to `source_commit`, revalidate the
held runner identities on every call, and call the existing projection/evaluation code without returning a closure:

```python
def project_e4_screen_trial_from_source(
    *, source_root: Path, source_commit: str, task_id: str, arm: str
) -> CandidateTrialProjection: ...

def evaluate_e4_screen_trial_from_source(
    *, source_root: Path, source_commit: str, task_id: str, arm: str,
    request: AgentRequest, result: AgentRun, trial_root: Path,
) -> TrialEvaluation: ...
```

In `transport_canary.py`, add frozen internal `E4AttemptRuntimeBindingV3` and
`_validate_e4_attempt_runtime_v3(..., expected_phase: str)`. It exact-snapshots packet/context, requires the sealed
permit body phase equals `expected_phase`, reseals roots, loads only that phase ledger, finds the unique reserved
attempt by evidence-root digest, and returns the derived phase/ordinal/slot/schedule/route/ledger facts. The helper is
internal; the public candidate never accepts `expected_phase`.

In `CommandAdapter._run_e4_authorized`, replace Canary literals only with sealed derived values:

```python
phase = body.get("authorization_phase")
if phase not in {"canary", "screen"} or binding.authorization_phase != phase:
    raise AdapterError("e4 adapter phase permit is invalid")
ledger = load_execution_ledger(
    root=ledger_root,
    experiment_generation=E4_GENERATION,
    authorization_phase=phase,
)
ordinal = binding.ledger_attempt_ordinal
attempts = ledger.get("attempts")
attempt = attempts[ordinal - 1] if type(attempts) is list and 1 <= ordinal <= len(attempts) else None
```

Retain every existing evidence/route/permit/schedule/worker/cap check. Canary additionally requires ordinal/call index
1. Screen requires evidence call index equal ordinal; neither path accepts a caller phase or scans another ledger.

- [ ] **Step 4: Implement the one-attempt candidate, closed artifacts and postcommit recovery**

In `coordinator.py`, add the exact signature from the approved design:

```python
def run_e4_screen_attempt_candidate_v1(
    *, adapter: CommandAdapter, phase_permit: E4PhasePermit,
    authorization_packet: Mapping[str, object], validation_context: Mapping[str, object],
    verification_time_utc: str, lock_root: Path, ledger_root: Path,
    evidence_root: TrialEvidenceRoot, source_root: Path,
) -> E4ScreenAttemptResult: ...

def recover_e4_screen_attempt_evidence_v1(
    *, ledger_root: Path, evidence_root: TrialEvidenceRoot, source_root: Path,
) -> E4ScreenAttemptResult: ...
```

Freeze `E4ScreenAttemptResult` as a final frozen/slots dataclass with these exact fields and order:

```python
SCREEN_RESULT_FIELDS = (
    "experiment_generation", "authorization_id", "authorization_phase", "manifest_digest",
    "source_commit", "stage_d_source_digest", "schedule_digest", "decision_contract_digest",
    "slot_id", "task_id", "arm", "repeat", "call_index", "ledger_attempt_ordinal",
    "replacement_of", "prompt_digest", "egress_receipt_digest", "reserved_ledger_digest",
    "committed_ledger_digest", "episode_judgment", "eligible", "invocation_started",
    "model_call_count", "failure_stage", "failure_code", "failure_retryable",
    "core_receipt_digest", "report_digest", "receipt_digest", "core_receipt_path",
    "report_path", "receipt_path",
)
```

Load the fixed schedule only from
`docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json`; select the reserved slot and derive exact
trial id `screen-{ordinal:02d}-{task_id}-{arm}`. Internally call the two fixed G10 functions. Persist bounded
`candidate-stdout.bin`, `candidate-stderr.bin` and canonical `screen-attempt-core-receipt-v1.json` before ledger
commit. The core has no future ledger/report/self head. Commit once with the core raw SHA-256 as `receipt_digest`,
then persist canonical `screen-attempt-report-v1.json` and `screen-attempt-receipt-v1.json`; reread/validate all bytes.

`recover_e4_screen_attempt_evidence_v1` accepts no adapter/permit, requires one matching committed Screen attempt,
and only creates missing postcommit report/receipt bytes or accepts byte-identical existing bytes. A reserved attempt
must go through existing worker-lease recovery first. Candidate fail/inconclusive is separate from ledger transport
success; started failures consume a call and are never replaced; pre-Popen replacement remains exclusively owned by
`reserve_bound_e4_attempt`. No loop exists in either new callable.

- [ ] **Step 5: Run the exact CS GREEN and regression ladder once**

```bash
set +e
python3 -m unittest "${cs_fqns[@]}" >"$round_dir/raw/green.log" 2>&1
green_exit=$?
python3 -m unittest \
  tools.ghb_phase1b.tests.test_adapter \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_g10_wiring \
  tools.ghb_phase1b.tests.test_transport_canary \
  tools.ghb_phase1b.tests.test_e4_screen_execution >"$round_dir/raw/affected.log" 2>&1
affected_exit=$?
python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations >"$round_dir/raw/security.log" 2>&1
security_exit=$?
python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' >"$round_dir/raw/full.log" 2>&1
full_exit=$?
set -e
printf '%s\n' "$green_exit" >"$round_dir/raw/green.exit"
printf '%s\n' "$affected_exit" >"$round_dir/raw/affected.exit"
printf '%s\n' "$security_exit" >"$round_dir/raw/security.exit"
printf '%s\n' "$full_exit" >"$round_dir/raw/full.exit"
stale_fail=tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
stale_error=tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
parse_unittest "$round_dir/raw/green.log" "$round_dir/raw/green.exit" 0 10 OK '' ''
parse_unittest "$round_dir/raw/affected.log" "$round_dir/raw/affected.exit" 0 174 'OK (skipped=1)' '' ''
parse_unittest "$round_dir/raw/security.log" "$round_dir/raw/security.exit" 0 140 OK '' ''
parse_unittest "$round_dir/raw/full.log" "$round_dir/raw/full.exit" 1 881 \
  'FAILED (failures=1, errors=1, skipped=2)' "$stale_fail" "$stale_error"
```

Use the exact `parse_unittest` installed by the shared shell preflight and record its literal function text SHA-256 in
the packet. Enumerate the unchanged nine-module inventory and require the historical 267 FQNs/counts/hash remain exact;
the ten new methods are a separate ordered inventory with SHA-256 recorded in CS. Compile the four changed production
modules. In the ten named tests patch
`_run_core`, `subprocess.Popen` and `socket.socket.connect` to raise if reached; require adapter fake-call count only,
and zero real Authority/socket/provider/model/Canary/Screen/network/push/host/sudo/deletion effects. Existing
regression-harness subprocesses outside the candidate tests are not Screen calls and are recorded separately.

- [ ] **Step 6: Commit exact eight and obtain CS R0 review**

Update root3 with `apply_patch`. Require exact paths/modes: new test is one `A 100644`; the four production files and
root3 are seven `M 100644`; no other path differs. Run `git diff --check`, Python compile, strict root validators and
root-state self-check. Commit exact subject `feat(stage-d): close e4 screen execution`, sole parent reviewed C0 plan.

Freeze CS packet with tests-only patch/RED, production diff, GREEN/affected/security/inventory/full raw logs and exact
parsers, callable signatures, schema field manifests, crash-prefix results, exact eleven-owner closure impact and all
effect counters. Fresh Spec/Quality review must return `0/0/0`. R1/R2 are bounded by the shared convergence rules.
Only reviewed `CS_REVIEWED_COMMIT/TREE` authorizes C1; Task9/external remain blocked.

---

### Task 2 (C1): Harden raw selector evidence and refreeze Task8.8

**Files:**

- Modify: `tools/ghb_phase1b/frozen_inputs.py`
- Modify tests: `tools/ghb_phase1b/tests/test_frozen_inputs.py`,
  `tools/ghb_phase1b/tests/test_task9_freeze.py`,
  `docs/evidence/test_stage_d_e4_clean_source_verifier.py`
- Modify independent verifier: `docs/evidence/stage_d_e4_clean_source_verifier.py`
- Replace: `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`
- Modify status: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `CS_REVIEWED_COMMIT/TREE` as direct parent and raw eleven-owner evidence source; Task1 restoration
  `79dc7f3adedce60d69c9d9c725798a036ee9e3ea` / `85c8b74c466b90e55d6de2ac733e1aa7d3effb03`
  remains ancestor/provenance only because CS intentionally changes final pre-switch owner bytes before refreeze.
- Produces: reviewed `TASK8_8_REVIEWED_COMMIT/TREE`; exact nine-path commit subject
  `fix(stage-d): harden restored protocol refreeze`.

- [ ] **Step 1: Write only the exact-three test/oracle RED delta**

In `test_selector_record_requires_seven_immutable_owners_and_exact_four_changes`, use the existing temp Git fixture.
For each selector in literal order `authorization.py`, `coordinator.py`, `live_boundary.py`, `transport_canary.py`,
leave its raw before/after payload equal, forge only its after closure SHA-256 to a different valid lowercase digest,
and use exact `subTest(control="forged selector summary", path=path)` plus `assertRaisesRegex(...,"did not change")`.
Add the hidden immutable control with the exact metadata and literal path:

```python
with self.subTest(
    control="hidden immutable raw drift",
    path="tools/ghb_phase1b/external_execution_lock.py",
), mock.patch.object(
    frozen_inputs,
    "stage_d_protocol_closure_record_at_tree",
    side_effect=hide_immutable_summary,
), self.assertRaisesRegex(FrozenInputError, "immutable"):
    selector_record(hidden_root, hidden_before, hidden_after)
```

In `test_selector_digest_rejects_shape_order_and_value_drift`, add one `authorization.py` pair-equality control:

```python
unchanged = copy.deepcopy(baseline)
unchanged[0]["after_size"] = unchanged[0]["before_size"]
unchanged[0]["after_sha256"] = unchanged[0]["before_sha256"]
with self.subTest(
    control="unchanged selector pair",
    path="tools/ghb_phase1b/authorization.py",
), self.assertRaisesRegex(FrozenInputError, "did not change"):
    record_digest(unchanged)
```

Add four unchanged-selector controls to the existing Task9 method using exact
`subTest(control="unchanged artifact selector pair", path=path)` and four raw `_tree_blob` equality controls to the
existing Task10 verifier method using exact `subTest(control="raw selector equality", path=path)`. Both require regex
`selector did not change`. Do not yet add the GREEN-only Task9 `_assert_source` relation check.

- [ ] **Step 2: Run and parse the dedicated four-method RED**

```bash
round_dir="$packet_root/C1/R0"
mkdir -p "$round_dir/raw"
set +e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_record_requires_seven_immutable_owners_and_exact_four_changes \
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_digest_rejects_shape_order_and_value_drift \
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift \
  docs.evidence.test_stage_d_e4_clean_source_verifier.StageDE4CleanSourceVerifierTests.test_raw_git_recompute_matches_exact_task9_freeze \
  >"$round_dir/raw/red.log" 2>&1
red_exit=$?
set -e
test "$red_exit" -eq 1
test "$(grep -Fxc 'FAILED (failures=14)' "$round_dir/raw/red.log")" -eq 1
test "$(grep -Ec '^Ran 4 tests? in ' "$round_dir/raw/red.log")" -eq 1
test "$(grep -Ec '^(ERROR|FAIL): ' "$round_dir/raw/red.log")" -eq 14
test "$(grep -Ec '^ERROR: ' "$round_dir/raw/red.log")" -eq 0
printf '%s\n' "$red_exit" >"$round_dir/raw/red.exit"
python3 - "$round_dir/raw/red.log" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
selectors = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
expected = []
constructor = "test_selector_record_requires_seven_immutable_owners_and_exact_four_changes"
for path in selectors:
    expected.append((constructor, "forged selector summary", path, "FrozenInputError not raised"))
expected.append((constructor, "hidden immutable raw drift",
                 "tools/ghb_phase1b/external_execution_lock.py", "FrozenInputError not raised"))
expected.append(("test_selector_digest_rejects_shape_order_and_value_drift",
                 "unchanged selector pair", selectors[0], "FrozenInputError not raised"))
for path in selectors:
    expected.append(("test_closed_artifacts_reject_schema_order_digest_and_binding_drift",
                     "unchanged artifact selector pair", path,
                     '"selector did not change" does not match'))
for path in selectors:
    expected.append(("test_raw_git_recompute_matches_exact_task9_freeze",
                     "raw selector equality", path, '"did not change" does not match'))
blocks = re.split(r"^={70}$", text, flags=re.MULTILINE)
failures = [block for block in blocks if block.startswith("\nFAIL: ") or block.startswith("FAIL: ")]
assert len(failures) == len(expected) == 14, len(failures)
for method, control, path, message in expected:
    matches = [block for block in failures if method in block and f"control='{control}'" in block
               and f"path='{path}'" in block and message in block]
    assert len(matches) == 1, (method, control, path, len(matches))
assert text.count("FAILED (failures=14)") == 1
assert not re.search(r"^(ERROR): ", text, flags=re.MULTILINE)
print("C1 exact fourteen subtest/message parser PASS")
PY
```

Expected: exact `Ran 4 / 14F / 0E / 0 skip`; the parsed subtests are 5 constructor, 1 digest, 4 Task9, 4 Task10.
Before any production edit, exact changed paths are the three tests only; production, artifact, root3, generator,
Task12P, starter-pack and benchmark are byte-identical to the reviewed plan base.

- [ ] **Step 3: Add the minimal three-way raw implementation**

In `stage_d_protocol_selector_change_record`, resolve both tree IDs and read all eleven literal owner payloads through
`_protocol_blob_at_tree` before deriving closure summaries:

```python
before_tree = _protocol_tree_oid(source_root, before_tree_oid)
after_tree = _protocol_tree_oid(source_root, after_tree_oid)
before_payloads = {
    path: _protocol_blob_at_tree(source_root, before_tree, path)
    for path in _STAGE_D_PROTOCOL_OWNER_PATHS
}
after_payloads = {
    path: _protocol_blob_at_tree(source_root, after_tree, path)
    for path in _STAGE_D_PROTOCOL_OWNER_PATHS
}
for path in _STAGE_D_PROTOCOL_IMMUTABLE_PATHS:
    if before_payloads[path] != after_payloads[path]:
        raise FrozenInputError(f"Stage-D protocol immutable owner drifted: {path}")
for path in _STAGE_D_PROTOCOL_SELECTOR_PATHS:
    if before_payloads[path] == after_payloads[path]:
        raise FrozenInputError(f"Stage-D protocol selector did not change: {path}")
```

Keep the independent `(before_size,before_sha256)!=(after_size,after_sha256)` validation. Add the equivalent pair
gate at the start of Task9 `_assert_source`; in Task10 `_selector_record`, directly compare raw before/after bytes and
raise `VerificationError(f"selector did not change: {path}")`. Keep the verifier independent from `frozen_inputs`.
Require explicit six identities in `recompute_freeze`/`verify_evidence_package`, explicit freeze commit/tree in binding,
manifest and receipt helpers, and required CLI flags for all six identities; no historical defaults remain.

Also add independent `recompute_task8_8_baseline(repo, *, baseline_commit, baseline_tree)` and CLI subcommand
`baseline --repo --baseline-commit --baseline-tree --output`. It must resolve the exact pair, read all eleven raw blobs
through the verifier's own Git-object parser, build the exact six-field Task8.8 artifact and write sorted indent-2
UTF-8 with one final LF. It must not import `frozen_inputs` or accept default identities.

Add independent precommit
`validate_task9_candidate_artifacts(repo, *, artifact_dir, baseline_commit, baseline_tree, scope_base_commit,
scope_base_tree, post_tree)`. It accepts a fresh directory containing exactly the four Task9 filenames, resolves the
two commit/tree pairs, recomputes all eleven post-tree raw blobs and the 7/4 equality/inequality relation, validates
schedule/headers/source-freeze canonical bytes and returns exactly
`{"source": True, "schedule": True, "canary": True, "screen": True}`. It never imports/calls the generator and has
no identity defaults.

- [ ] **Step 4: Rebuild the Task8.8 artifact twice and install exact bytes**

```bash
production_artifact="$round_dir/task8-8.production.json"
independent_artifact="$round_dir/task8-8.independent.json"
python3 - "$repo_root" "$CS_REVIEWED_COMMIT" "$CS_REVIEWED_TREE" "$production_artifact" <<'PY'
from pathlib import Path
import json, subprocess, sys
from tools.ghb_phase1b.frozen_inputs import stage_d_protocol_baseline_artifact_at_tree
repo, commit, tree, output = sys.argv[1:]
assert subprocess.check_output(["git", "-C", repo, "rev-parse", f"{commit}^{{tree}}"], text=True).strip() == tree
value = stage_d_protocol_baseline_artifact_at_tree(Path(repo), tree)
assert set(value) == {
    "record_type", "schema_version", "protocol_closure_record", "protocol_closure_digest",
    "immutable_owner_paths", "selector_owner_paths",
}
Path(output).write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY
python3 docs/evidence/stage_d_e4_clean_source_verifier.py baseline \
  --repo "$repo_root" --baseline-commit "$CS_REVIEWED_COMMIT" \
  --baseline-tree "$CS_REVIEWED_TREE" --output "$independent_artifact"
cmp "$production_artifact" "$independent_artifact"
python3 - "$production_artifact" <<'PY'
from pathlib import Path
import json, sys
payload = Path(sys.argv[1]).read_bytes()
assert payload.endswith(b"\n") and not payload.endswith(b"\n\n")
value = json.loads(payload)
files = value["protocol_closure_record"]["files"]
assert len(files) == 11 and len(value["immutable_owner_paths"]) == 7
assert len(value["selector_owner_paths"]) == 4
assert all(len(item["sha256"]) == 71 and item["sha256"].startswith("sha256:") for item in files)
print("Task8.8 dual artifact bytes/schema PASS")
PY
python3 - docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json \
  "$production_artifact" >"$round_dir/task8-8.apply-patch" <<'PY'
from pathlib import Path
import sys
target, source = map(Path, sys.argv[1:])
old = target.read_text(encoding="utf-8").splitlines()
new = source.read_text(encoding="utf-8").splitlines()
print("*** Begin Patch")
print(f"*** Update File: {target.resolve()}")
print("@@")
for line in old: print("-" + line)
for line in new: print("+" + line)
print("*** End Patch")
PY
```

Pass the exact generated `task8-8.apply-patch` bytes to the `apply_patch` tool, then `cmp` the tracked artifact against
both candidates. Never copy, restore or seed the rejected artifact. Hash both candidates, patch and tracked bytes;
`commands.json` records both literal argv arrays and the `apply_patch` artifact digest.

- [ ] **Step 5: Run the fixed C1 acceptance ladder**

Use the exact `parse_unittest` installed by the shared shell preflight. It checks the saved exit, single `Ran`, single
exact terminal summary, separate exact FAIL/ERROR FQN multisets and common import/fixture/environment failures.

Run these literal commands, each exactly once for the candidate byte identity:

```bash
four=(
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_record_requires_seven_immutable_owners_and_exact_four_changes
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_digest_rejects_shape_order_and_value_drift
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift
  docs.evidence.test_stage_d_e4_clean_source_verifier.StageDE4CleanSourceVerifierTests.test_raw_git_recompute_matches_exact_task9_freeze
)
set +e
python3 -m unittest "${four[@]}" >"$round_dir/raw/green-four.log" 2>&1
green_exit=$?
set -e
printf '%s\n' "$green_exit" >"$round_dir/raw/green-four.exit"
parse_unittest "$round_dir/raw/green-four.log" "$round_dir/raw/green-four.exit" 0 4 OK '' ''

set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs \
  docs.evidence.test_stage_d_e4_clean_source_verifier \
  >"$round_dir/raw/affected.log" 2>&1
affected_exit=$?
set -e
printf '%s\n' "$affected_exit" >"$round_dir/raw/affected.exit"
parse_unittest "$round_dir/raw/affected.log" "$round_dir/raw/affected.exit" 0 38 'OK (skipped=2)' '' ''

set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  >"$round_dir/raw/security.log" 2>&1
security_exit=$?
set -e
printf '%s\n' "$security_exit" >"$round_dir/raw/security.exit"
parse_unittest "$round_dir/raw/security.log" "$round_dir/raw/security.exit" 0 140 OK '' ''

python3 - >"$round_dir/raw/inventory.txt" <<'PY'
import hashlib, unittest
modules = (
    "tools.ghb_phase1b.tests.test_generation_contract",
    "tools.ghb_phase1b.tests.test_auth_route",
    "tools.ghb_phase1b.tests.test_authorization_packet",
    "tools.ghb_phase1b.tests.test_manifest",
    "tools.ghb_phase1b.tests.test_live_boundary",
    "tools.ghb_phase1b.tests.test_coordinator",
    "tools.ghb_phase1b.tests.test_egress_integration",
    "tools.ghb_phase1b.tests.test_stage_d_security_regressions",
    "tools.ghb_phase1b.tests.test_transport_canary",
)
def leaves(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from leaves(test)
        else:
            yield test
ids, counts = [], []
for module in modules:
    current = [test.id() for test in leaves(unittest.defaultTestLoader.loadTestsFromName(module))]
    counts.append(len(current)); ids.extend(current)
preimage = "".join(f"{item}\n" for item in ids).encode()
assert counts == [10,21,40,27,32,35,8,20,74]
assert len(ids) == len(set(ids)) == 267
assert hashlib.sha256(preimage).hexdigest() == "fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb"
print(*ids, sep="\n")
print("counts=10,21,40,27,32,35,8,20,74\ntotal=267 unique=267")
print("sha256=fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb")
PY

set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs \
  tools.ghb_phase1b.tests.test_task9_freeze \
  docs.evidence.test_stage_d_e4_clean_source_verifier \
  >"$round_dir/raw/phase-42.log" 2>&1
phase_exit=$?
set -e
printf '%s\n' "$phase_exit" >"$round_dir/raw/phase-42.exit"
stale_fail=tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
stale_error=tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
parse_unittest "$round_dir/raw/phase-42.log" "$round_dir/raw/phase-42.exit" 1 42 \
  'FAILED (failures=1, errors=1, skipped=2)' "$stale_fail" "$stale_error"

set +e
python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' \
  >"$round_dir/raw/full.log" 2>&1
full_exit=$?
set -e
printf '%s\n' "$full_exit" >"$round_dir/raw/full.exit"
parse_unittest "$round_dir/raw/full.log" "$round_dir/raw/full.exit" 1 881 \
  'FAILED (failures=1, errors=1, skipped=2)' "$stale_fail" "$stale_error"
```

The exact two phase/full headers are:

```text
FAIL: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
ERROR: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
```

Hash every raw/exit/inventory file. `commands.json` records the arrays above and `effects.json` records exact integer
zeros for network, push, host writes, Authority calls, socket connects, provider, model, Canary, Screen, sudo and
deletion; no command outside the recorded local Git/Python validator argv is permitted.

- [ ] **Step 6: Commit exact nine and obtain C1 R0 review**

Update root3 with `apply_patch`. Require exact paths:

```text
docs/evidence/stage_d_e4_clean_source_verifier.py
docs/evidence/test_stage_d_e4_clean_source_verifier.py
docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json
findings.md
progress.md
task_plan.md
tools/ghb_phase1b/frozen_inputs.py
tools/ghb_phase1b/tests/test_frozen_inputs.py
tools/ghb_phase1b/tests/test_task9_freeze.py
```

Run Python compile, exact-nine/protected-zero, root3 combined docs gate and `git diff --check`; commit subject
`fix(stage-d): harden restored protocol refreeze`, sole parent reviewed CS commit. Resolve
`TASK8_8_REVIEWED_COMMIT/TREE`, rerun both production and independent baseline builders against that exact committed
pair, and require both are byte-identical to the tracked artifact; exact11 bytes are unchanged from CS, while the
artifact now binds the reviewed Task8.8 commit tree used by C2–C4. Freeze the full packet and obtain C1 R0 Spec/Quality
`0/0/0`. R1/R2 inspect only accepted findings, repair diff and affected gates; Task9 remains blocked until PASS.

---

### Task 3 (C2): Create the reviewed Task9 direct-parent authorization

**Files:**

- Create: `docs/superpowers/specs/2026-08-13-stage-d-e4-task9-scope-authorization.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `TASK8_8_REVIEWED_COMMIT/TREE`.
- Produces: reviewed `TASK9_SCOPE_BASE_COMMIT/TREE`, exact direct parent for C3.

- [ ] **Step 1: Write the exact docs-only authorization record**

The record names the reviewed Task8.8 pair; lists C3 exact25 paths verbatim; freezes the eleven assignment matrix,
exact18 staged inputs, four artifact names, exact RED FQN/header set derived in Task 4 Step 1 below, full
`881/OK/skipped=2`, protected-zero and subject/parent rules. It states executable/oracle/artifact writes none until its
fresh review passes and never embeds Task9's future commit/tree in a tracked artifact.

- [ ] **Step 2: Commit and review exact four docs**

Require changed paths equal the new authorization plus root3; executable/oracle/artifact/starter/benchmark bytes zero.
Run the combined docs gate, commit `docs(stage-d): authorize rebuilt e4 source freeze` with sole parent the reviewed
C1 commit, and obtain fresh Spec/Plan/Quality `0/0/0`. The resulting pair is `TASK9_SCOPE_BASE_COMMIT/TREE`; no C3 write
occurs before PASS.

---

### Task 4 (C3): Switch e3→e4 and rebuild the four Task9 artifacts

**Files:**

- Modify production: `tools/ghb_phase1b/generation_contract.py`, `auth_route.py`, `authorization.py`, `manifest.py`,
  `live_boundary.py`, `coordinator.py`, `transport_canary.py`
- Modify tests: `test_generation_contract.py`, `test_auth_route.py`, `test_authorization_packet.py`, `test_manifest.py`,
  `test_live_boundary.py`, `test_coordinator.py`, `test_egress_integration.py`,
  `test_stage_d_security_regressions.py`, `test_transport_canary.py`, `test_task9_freeze.py`
- Modify generator: `docs/superpowers/scripts/stage_d_e4_task9_freeze.py`
- Replace four files under `docs/superpowers/evidence/`: `stage-d-e4-task9-source-freeze.json`,
  `stage-d-e4-task9-screen-schedule-freeze.json`, `stage-d-e4-task9-canary-ledger-header.json`,
  `stage-d-e4-task9-screen-ledger-header.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `TASK8_8_REVIEWED_COMMIT/TREE` and `TASK9_SCOPE_BASE_COMMIT/TREE`.
- Produces: reviewed `TASK9_FREEZE_COMMIT/TREE`, exact25, `LIVE=e4`, Authority execution still locked.

- [ ] **Step 1: Write the exact C3 RED before source assignments**

Make the ten named test modules require e4 public selectors, explicit Task8.8 and Task9-scope identities, a completely
empty output directory and an independent raw-Git four-artifact validator. Freeze these 18 staged inputs in both the
generator and an independent test literal: generator; seven production files; ten test files including Task9 freeze.

The eleven assignment witnesses use these exact identity assertions; aliases, equivalent wrappers and string-only
name checks are not substitutes:

```python
self.assertEqual(generation_contract.LIVE_SOL_HIGH_GENERATION, generation_contract.E4_SOL_HIGH_GENERATION)
self.assertEqual(auth_route.AUTH_ROUTE_RECORD_TYPE, auth_route._DORMANT_E4_AUTH_ROUTE_RECORD_TYPE)
self.assertEqual(auth_route.AUTH_ROUTE_CONTRACT_ID, auth_route._DORMANT_E4_AUTH_ROUTE_CONTRACT_ID)
self.assertEqual(auth_route.AUTH_ROUTE_EXPERIMENT_GENERATION, auth_route._DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION)
self.assertIs(auth_route.build_auth_route_contract, auth_route.build_e4_auth_route_contract_v2)
self.assertIs(auth_route.validate_auth_route_contract, auth_route.validate_e4_auth_route_contract_v2)
self.assertIs(authorization.validate_authorization_packet, authorization.validate_e4_authorization_packet_v2)
self.assertIs(manifest.validate_manifest, manifest.validate_e4_manifest_v2)
self.assertIs(live_boundary.validate_live_boundary, live_boundary.validate_e4_boundary_candidate_v2)
self.assertIs(coordinator.run_screen, coordinator.run_e4_screen_attempt_candidate_v1)
self.assertIs(transport_canary.run_transport_canary, transport_canary.run_e4_transport_canary_v3)
```

Before production edits, run this exact assignment RED and require `Ran 11 / 11F / 0E / 0 skip` with exactly these
FQNs and no others:

```text
tools.ghb_phase1b.tests.test_generation_contract.GenerationContractTests.test_e4_generation_contract_is_canonical_live_named_and_execution_locked
tools.ghb_phase1b.tests.test_generation_contract.GenerationContractTests.test_e4_is_the_only_live_sol_high_generation
tools.ghb_phase1b.tests.test_auth_route.AuthRouteTests.test_reopened_historical_apis_keep_exact_signatures_and_future_selector_split
tools.ghb_phase1b.tests.test_authorization_packet.AuthorizationPacketTests.test_public_authorization_selector_is_exact_e4_v2
tools.ghb_phase1b.tests.test_manifest.ManifestTests.test_public_manifest_selector_is_exact_e4_v2
tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_public_live_boundary_selector_is_exact_e4_v2
tools.ghb_phase1b.tests.test_coordinator.CoordinatorTests.test_public_screen_selector_is_exact_e4_v3
tools.ghb_phase1b.tests.test_egress_integration.ZeroModelEgressIntegrationTests.test_e4_transport_runner_is_the_exact_live_selector
tools.ghb_phase1b.tests.test_egress_integration.ZeroModelEgressIntegrationTests.test_live_integration_generation_is_exact_e4
tools.ghb_phase1b.tests.test_stage_d_security_regressions.StageDSecurityRegressionTests.test_e4_permit_work_selects_live_generation_e4
tools.ghb_phase1b.tests.test_transport_canary.TransportCanaryTests.test_transport_runners_have_exact_generation_specific_interfaces
```

Run a separate exact-two artifact RED and require exit 1, `Ran 2`, one FAIL plus one ERROR, exact FQNs:

```text
FAIL: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
ERROR: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
```

Use these literal RED commands and parser before any production assignment:

```bash
round_dir="$packet_root/C3/R0"
mkdir -p "$round_dir/raw"
assignment_fqns=(
  tools.ghb_phase1b.tests.test_generation_contract.GenerationContractTests.test_e4_generation_contract_is_canonical_live_named_and_execution_locked
  tools.ghb_phase1b.tests.test_generation_contract.GenerationContractTests.test_e4_is_the_only_live_sol_high_generation
  tools.ghb_phase1b.tests.test_auth_route.AuthRouteTests.test_reopened_historical_apis_keep_exact_signatures_and_future_selector_split
  tools.ghb_phase1b.tests.test_authorization_packet.AuthorizationPacketTests.test_public_authorization_selector_is_exact_e4_v2
  tools.ghb_phase1b.tests.test_manifest.ManifestTests.test_public_manifest_selector_is_exact_e4_v2
  tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_public_live_boundary_selector_is_exact_e4_v2
  tools.ghb_phase1b.tests.test_coordinator.CoordinatorTests.test_public_screen_selector_is_exact_e4_v3
  tools.ghb_phase1b.tests.test_egress_integration.ZeroModelEgressIntegrationTests.test_e4_transport_runner_is_the_exact_live_selector
  tools.ghb_phase1b.tests.test_egress_integration.ZeroModelEgressIntegrationTests.test_live_integration_generation_is_exact_e4
  tools.ghb_phase1b.tests.test_stage_d_security_regressions.StageDSecurityRegressionTests.test_e4_permit_work_selects_live_generation_e4
  tools.ghb_phase1b.tests.test_transport_canary.TransportCanaryTests.test_transport_runners_have_exact_generation_specific_interfaces
)
set +e
python3 -m unittest "${assignment_fqns[@]}" >"$round_dir/raw/assignment-red.log" 2>&1
assignment_exit=$?
python3 -m unittest \
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute \
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate \
  >"$round_dir/raw/artifact-red.log" 2>&1
artifact_exit=$?
set -e
printf '%s\n' "$assignment_exit" >"$round_dir/raw/assignment-red.exit"
printf '%s\n' "$artifact_exit" >"$round_dir/raw/artifact-red.exit"
python3 - "$round_dir/raw/assignment-red.log" "$round_dir/raw/artifact-red.log" \
  "$round_dir/raw/assignment-red.exit" "$round_dir/raw/artifact-red.exit" "${assignment_fqns[@]}" <<'PY'
from collections import Counter
from pathlib import Path
import re, sys
assignment, artifact, assignment_exit, artifact_exit, *expected_assignment = sys.argv[1:]
assert Path(assignment_exit).read_text().strip() == "1"
assert Path(artifact_exit).read_text().strip() == "1"
def parse(path):
    text = Path(path).read_text(encoding="utf-8")
    ran = re.findall(r"^Ran ([0-9]+) tests? in ", text, flags=re.MULTILINE)
    terminal = re.findall(r"^FAILED \(.+\)$", text, flags=re.MULTILINE)
    headers = re.findall(r"^(FAIL|ERROR): [^(]+ \(([^)]+)\)$", text, flags=re.MULTILINE)
    for forbidden in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
        assert forbidden not in text
    return text, ran, terminal, headers
text, ran, terminal, headers = parse(assignment)
assert ran == ["11"] and terminal == ["FAILED (failures=11)"]
assert Counter(headers) == Counter(("FAIL", item) for item in expected_assignment)
text, ran, terminal, headers = parse(artifact)
expected_artifact = Counter({
    ("FAIL", "tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute"): 1,
    ("ERROR", "tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate"): 1,
})
assert ran == ["2"] and terminal == ["FAILED (failures=1, errors=1)"]
assert Counter(headers) == expected_artifact
print("C3 exact eleven plus exact two RED parser PASS")
PY
```

The C3 R0 `commands.json` records both ordered argv arrays, cwd, six identities, raw hashes and zero effect counters.
Historical e3 fixtures stay GREEN. Any import/fixture/environment failure invalidates RED. Production and tracked Task9
artifacts remain byte-identical to C2.

- [ ] **Step 2: Apply the exact eleven assignments as the final runtime/test edit**

```python
LIVE_SOL_HIGH_GENERATION = E4_SOL_HIGH_GENERATION
AUTH_ROUTE_RECORD_TYPE = _DORMANT_E4_AUTH_ROUTE_RECORD_TYPE
AUTH_ROUTE_CONTRACT_ID = _DORMANT_E4_AUTH_ROUTE_CONTRACT_ID
AUTH_ROUTE_EXPERIMENT_GENERATION = _DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION
build_auth_route_contract = build_e4_auth_route_contract_v2
validate_auth_route_contract = validate_e4_auth_route_contract_v2
validate_authorization_packet = validate_e4_authorization_packet_v2
validate_manifest = validate_e4_manifest_v2
validate_live_boundary = validate_e4_boundary_candidate_v2
run_screen = run_e4_screen_attempt_candidate_v1
run_transport_canary = run_e4_transport_canary_v3
```

No deep function, Authority, ledger, adapter, closure helper or other runtime change is allowed. Any later runtime/test
or generator edit invalidates this candidate and requires a fresh C3 RED from the reviewed C2 base.

- [ ] **Step 3: Stage exact18 and generate into one fresh empty directory**

Stage the generator, seven production files and ten tests. Require no unstaged input and cached path set exactly equals
the independent `EXPECTED_STAGED_INPUT_PATHS`. Run the generator with required flags
`--source-root`, `--task8-8-commit`, `--task8-8-tree`, `--task9-scope-base-commit`,
`--task9-scope-base-tree`, `--output-dir`. The output directory must be empty, nonsymlink and outside tracked paths.

```bash
git add -- \
  docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  tools/ghb_phase1b/auth_route.py \
  tools/ghb_phase1b/authorization.py \
  tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/generation_contract.py \
  tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/manifest.py \
  tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/tests/test_auth_route.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py \
  tools/ghb_phase1b/tests/test_coordinator.py \
  tools/ghb_phase1b/tests/test_egress_integration.py \
  tools/ghb_phase1b/tests/test_generation_contract.py \
  tools/ghb_phase1b/tests/test_live_boundary.py \
  tools/ghb_phase1b/tests/test_manifest.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py \
  tools/ghb_phase1b/tests/test_task9_freeze.py \
  tools/ghb_phase1b/tests/test_transport_canary.py
test -z "$(git diff --name-only)"
git diff --cached --name-only "$TASK9_SCOPE_BASE_COMMIT" | LC_ALL=C sort >"$round_dir/staged.actual"
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' | LC_ALL=C sort >"$round_dir/staged.expected"
from tools.ghb_phase1b.tests.test_task9_freeze import EXPECTED_STAGED_INPUT_PATHS
print(*EXPECTED_STAGED_INPUT_PATHS, sep="\n")
PY
diff -u "$round_dir/staged.expected" "$round_dir/staged.actual"
test "$(wc -l <"$round_dir/staged.actual")" -eq 18
git diff --cached --raw --no-abbrev "$TASK9_SCOPE_BASE_COMMIT" >"$round_dir/exact18.raw"
python3 - "$round_dir/exact18.raw" <<'PY'
from pathlib import Path
import re, sys
lines = Path(sys.argv[1]).read_text().splitlines()
assert len(lines) == 18
pattern = re.compile(r"^:100644 100644 [0-9a-f]{40} [0-9a-f]{40} M\t(.+)$")
paths = []
for line in lines:
    match = pattern.fullmatch(line)
    assert match, line
    paths.append(match.group(1))
assert len(paths) == len(set(paths)) == 18
print("exact18 mode/type/status PASS")
PY
task9_output="$(mktemp -d -p "$round_dir" task9-build.XXXXXX)"
test -z "$(find "$task9_output" -mindepth 1 -maxdepth 1 -print -quit)"
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
  docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  --source-root "$repo_root" \
  --task8-8-commit "$TASK8_8_REVIEWED_COMMIT" \
  --task8-8-tree "$TASK8_8_REVIEWED_TREE" \
  --task9-scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" \
  --task9-scope-base-tree "$TASK9_SCOPE_BASE_TREE" \
  --output-dir "$task9_output"
staged_tree="$(git write-tree)"
python3 - "$repo_root" "$task9_output" \
  "$TASK8_8_REVIEWED_COMMIT" "$TASK8_8_REVIEWED_TREE" \
  "$TASK9_SCOPE_BASE_COMMIT" "$TASK9_SCOPE_BASE_TREE" "$staged_tree" <<'PY' \
  >"$round_dir/raw/independent-precommit.json"
from pathlib import Path
import json, sys
from docs.evidence.stage_d_e4_clean_source_verifier import validate_task9_candidate_artifacts
repo, artifacts, bc, bt, sc, st, post_tree = sys.argv[1:]
result = validate_task9_candidate_artifacts(
    Path(repo), artifact_dir=Path(artifacts), baseline_commit=bc, baseline_tree=bt,
    scope_base_commit=sc, scope_base_tree=st, post_tree=post_tree,
)
assert result == {"source": True, "schedule": True, "canary": True, "screen": True}
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
PY
```

Expected: exactly four regular canonical one-line JSON files. The independent validator recomputes from raw Git,
requires seven immutable payloads equal, four selector payloads unequal, exact-eight source schema, exact 40 unique
Screen slots, Canary caps `(1,0,1,0)`, Screen caps `(40,1,80,1)`, generation cap 41 and all permit/issue/intent/marker
fields null. It must not import or call the generator.

- [ ] **Step 4: Install exact four through a custom apply_patch and stage exact25**

Generate a one-line replacement patch, apply it with `apply_patch`, and `cmp` each tracked byte with the fresh output.
Update root3, stage root3 and require final cached set equals seven production + ten tests + generator + four artifacts
+ root3 = exact25; every entry is nonempty status `M`, mode `100644`, no A/D/R/C/type/mode drift.

```bash
python3 - "$task9_output" "$round_dir/task9-artifacts.apply_patch" <<'PY'
from pathlib import Path
import sys
source, destination = map(Path, sys.argv[1:])
names = (
    "stage-d-e4-task9-source-freeze.json",
    "stage-d-e4-task9-screen-schedule-freeze.json",
    "stage-d-e4-task9-canary-ledger-header.json",
    "stage-d-e4-task9-screen-ledger-header.json",
)
lines = ["*** Begin Patch"]
for name in names:
    tracked = Path("docs/superpowers/evidence") / name
    old = tracked.read_text(encoding="utf-8").splitlines()
    new = (source / name).read_text(encoding="utf-8").splitlines()
    assert len(old) == len(new) == 1 and old != new
    lines.extend((f"*** Update File: {tracked}", "@@", f"-{old[0]}", f"+{new[0]}"))
lines.append("*** End Patch")
destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
# Pass the exact bytes of "$round_dir/task9-artifacts.apply_patch" to the apply_patch tool once.
for name in \
  stage-d-e4-task9-source-freeze.json \
  stage-d-e4-task9-screen-schedule-freeze.json \
  stage-d-e4-task9-canary-ledger-header.json \
  stage-d-e4-task9-screen-ledger-header.json
do
  cmp "$task9_output/$name" "docs/superpowers/evidence/$name"
done
git add -- docs/superpowers/evidence/stage-d-e4-task9-*.json \
  task_plan.md findings.md progress.md
git diff --cached --name-only "$TASK9_SCOPE_BASE_COMMIT" | LC_ALL=C sort >"$round_dir/exact25.paths"
test "$(wc -l <"$round_dir/exact25.paths")" -eq 25
git diff --cached --raw --no-abbrev "$TASK9_SCOPE_BASE_COMMIT" >"$round_dir/exact25.raw"
python3 - "$round_dir/exact25.raw" "$round_dir/staged.expected" <<'PY'
from pathlib import Path
import re, sys
lines = Path(sys.argv[1]).read_text().splitlines()
inputs = set(Path(sys.argv[2]).read_text().splitlines())
pattern = re.compile(r"^:100644 100644 [0-9a-f]{40} [0-9a-f]{40} M\t(.+)$")
paths = []
for line in lines:
    match = pattern.fullmatch(line)
    assert match, line
    paths.append(match.group(1))
artifacts = {f"docs/superpowers/evidence/{name}" for name in (
    "stage-d-e4-task9-source-freeze.json",
    "stage-d-e4-task9-screen-schedule-freeze.json",
    "stage-d-e4-task9-canary-ledger-header.json",
    "stage-d-e4-task9-screen-ledger-header.json",
)}
root3 = {"task_plan.md", "findings.md", "progress.md"}
assert set(paths) == inputs | artifacts | root3
assert len(paths) == len(set(paths)) == 25
print("exact25 path/mode/type/status PASS")
PY
```

- [ ] **Step 5: Run GREEN, full0, security, compile and effect gates**

Run the ten-module command and require exit 0/no header. Run unfiltered discovery once and parse exact exit 0,
`Ran 881`, `OK (skipped=2)`, no FAIL/ERROR. Run security modules
`test_external_execution_lock`, `test_formal_hard_deny`, `test_stage_d_security_regressions`,
`test_e4_phase_security_mutations`; compile every `tools/ghb_phase1b/**/*.py`; validate both fresh and tracked artifact
directories. Require network/push/host/Authority/socket/provider/model/Canary/Screen/sudo/deletion counters zero.

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_generation_contract \
  tools.ghb_phase1b.tests.test_auth_route \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_manifest \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_egress_integration \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_transport_canary \
  tools.ghb_phase1b.tests.test_task9_freeze >"$round_dir/raw/green.log" 2>&1
green_exit=$?
python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' >"$round_dir/raw/full.log" 2>&1
full_exit=$?
python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  >"$round_dir/raw/security.log" 2>&1
security_exit=$?
set -e
printf '%s\n' "$green_exit" >"$round_dir/raw/green.exit"
printf '%s\n' "$full_exit" >"$round_dir/raw/full.exit"
printf '%s\n' "$security_exit" >"$round_dir/raw/security.exit"
python3 - \
  "$round_dir/raw/green.log" "$round_dir/raw/green.exit" 271 OK \
  "$round_dir/raw/full.log" "$round_dir/raw/full.exit" 881 'OK (skipped=2)' \
  "$round_dir/raw/security.log" "$round_dir/raw/security.exit" 56 OK <<'PY'
from pathlib import Path
import re, sys
args = sys.argv[1:]
assert len(args) == 12
for index in range(0, len(args), 4):
    log, exit_file, expected_count, expected_summary = args[index:index+4]
    text = Path(log).read_text(encoding="utf-8")
    assert Path(exit_file).read_text().strip() == "0"
    assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == [expected_count]
    terminal = re.findall(r"^(?:OK(?: \(skipped=[0-9]+\))?|FAILED \(.+\))$", text, re.MULTILINE)
    assert terminal == [expected_summary]
    assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C3 GREEN/full/security parser PASS")
PY
second_output="$(mktemp -d -p "$round_dir" task9-rebuild.XXXXXX)"
test -z "$(find "$second_output" -mindepth 1 -maxdepth 1 -print -quit)"
python3 docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  --source-root "$repo_root" \
  --task8-8-commit "$TASK8_8_REVIEWED_COMMIT" \
  --task8-8-tree "$TASK8_8_REVIEWED_TREE" \
  --task9-scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" \
  --task9-scope-base-tree "$TASK9_SCOPE_BASE_TREE" \
  --output-dir "$second_output" >"$round_dir/raw/rebuild.log" 2>&1
for name in \
  stage-d-e4-task9-source-freeze.json \
  stage-d-e4-task9-screen-schedule-freeze.json \
  stage-d-e4-task9-canary-ledger-header.json \
  stage-d-e4-task9-screen-ledger-header.json
do
  cmp "$task9_output/$name" "$second_output/$name"
  cmp "$second_output/$name" "docs/superpowers/evidence/$name"
done
python3 - >"$round_dir/raw/compile.log" <<'PY'
from pathlib import Path
for path in sorted(Path("tools/ghb_phase1b").rglob("*.py")):
    compile(path.read_bytes(), str(path), "exec")
print("compile PASS")
PY
```

Require the parser, both `cmp` loops and compile exit 0. Hash all raw and exit files and write the exact local command
ledger plus zero network/push/host/Authority/socket/provider/model/Canary/Screen/sudo/deletion effect counters.

- [ ] **Step 6: Commit exact25, recompute postcommit and review**

Commit `feat(stage-d): freeze e4 source candidate`, sole parent reviewed C2. Resolve `TASK9_FREEZE_COMMIT/TREE`,
recompute all artifacts from that exact commit tree and require equality with the staged accepted records:

```bash
TASK9_FREEZE_COMMIT="$(git rev-parse HEAD)"
TASK9_FREEZE_TREE="$(git rev-parse HEAD^{tree})"
postcommit_output="$(mktemp -d -p "$round_dir" task9-postcommit.XXXXXX)"
python3 docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  --source-root "$repo_root" --task8-8-commit "$TASK8_8_REVIEWED_COMMIT" \
  --task8-8-tree "$TASK8_8_REVIEWED_TREE" --task9-scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" \
  --task9-scope-base-tree "$TASK9_SCOPE_BASE_TREE" --output-dir "$postcommit_output"
for name in \
  stage-d-e4-task9-source-freeze.json stage-d-e4-task9-screen-schedule-freeze.json \
  stage-d-e4-task9-canary-ledger-header.json stage-d-e4-task9-screen-ledger-header.json
do
  cmp "$postcommit_output/$name" "docs/superpowers/evidence/$name"
done
python3 - "$repo_root" "$TASK9_FREEZE_COMMIT" "$TASK9_FREEZE_TREE" \
  "$TASK9_SCOPE_BASE_COMMIT" "$TASK9_SCOPE_BASE_TREE" \
  "$TASK8_8_REVIEWED_COMMIT" "$TASK8_8_REVIEWED_TREE" <<'PY' \
  >"$round_dir/raw/independent-postcommit.json"
from pathlib import Path
import json, sys
from docs.evidence.stage_d_e4_clean_source_verifier import recompute_freeze
repo, fc, ft, sc, st, bc, bt = sys.argv[1:]
value = recompute_freeze(
    Path(repo), freeze_commit=fc, freeze_tree=ft, scope_base_commit=sc, scope_base_tree=st,
    reviewed_baseline_commit=bc, reviewed_baseline_tree=bt,
)
assert value["immutable_owner_count"] == 7 and value["selector_owner_count"] == 4
print(json.dumps({
    "baseline_digest": value["baseline_digest"],
    "post_switch_digest": value["post_switch_digest"],
    "selector_digest": value["selector_digest"],
}, sort_keys=True, separators=(",", ":")))
PY
```

Freeze C3 R0 packet and obtain source/freeze Spec/Quality `0/0/0`; old/stale/failed output is never a retry seed.

---

### Task 5 (C4): Build detached Task10 evidence and its review child

**Files:**

- Replace in evidence child: `docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json`,
  `20260811-ghb-stage-d-e4-clean-source-evidence.json`, `20260811-ghb-stage-d-e4-test-receipt.json`,
  `20260811-ghb-stage-d-e4-clean-source-review-handoff.md`
- Modify in evidence child: `task_plan.md`, `findings.md`, `progress.md`
- Replace in review child: `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json`
- Modify in review child: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `TASK9_FREEZE_COMMIT/TREE`, `TASK9_SCOPE_BASE_COMMIT/TREE`,
  `TASK8_8_REVIEWED_COMMIT/TREE`.
- Produces: `TASK10_EVIDENCE_COMMIT/TREE` exact-seven child, then
  `TASK10_REVIEWED_SOURCE_COMMIT/TREE` exact-four child eligible only to request C5 push authorization.

- [ ] **Step 1: Create a detached, branchless, remote-free local clone**

```bash
require_pair "$TASK9_FREEZE_COMMIT" "$TASK9_FREEZE_TREE"
require_pair "$TASK9_SCOPE_BASE_COMMIT" "$TASK9_SCOPE_BASE_TREE"
require_pair "$TASK8_8_REVIEWED_COMMIT" "$TASK8_8_REVIEWED_TREE"
test "$(git rev-parse HEAD)" = "$TASK9_FREEZE_COMMIT"
round_dir="$packet_root/C4/R0"
mkdir -p "$round_dir/raw"
clone_root="$(mktemp -d -p "$round_dir" clean-clone.XXXXXX)"
git clone --no-local --no-hardlinks --no-checkout "$repo_root" "$clone_root/repo"
git -C "$clone_root/repo" checkout --detach "$TASK9_FREEZE_COMMIT"
git -C "$clone_root/repo" remote remove origin
for branch in $(git -C "$clone_root/repo" branch --format='%(refname:short)'); do
  git -C "$clone_root/repo" branch -D "$branch"
done
test -z "$(git -C "$clone_root/repo" remote)"
test -z "$(git -C "$clone_root/repo" branch --format='%(refname)')"
test -z "$(git -C "$clone_root/repo" status --porcelain=v1)"
```

- [ ] **Step 2: Generate the exact three evidence records from the detached bytes**

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
  "$clone_root/repo/docs/evidence/stage_d_e4_clean_source_verifier.py" generate \
  --repo "$clone_root/repo" \
  --freeze-commit "$TASK9_FREEZE_COMMIT" --freeze-tree "$TASK9_FREEZE_TREE" \
  --scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" --scope-base-tree "$TASK9_SCOPE_BASE_TREE" \
  --baseline-commit "$TASK8_8_REVIEWED_COMMIT" --baseline-tree "$TASK8_8_REVIEWED_TREE" \
  --binding-out "$round_dir/binding.json" \
  --receipt-out "$round_dir/receipt.json" \
  --manifest-out "$round_dir/manifest.json" \
  >"$round_dir/raw/generate-summary.json"
```

Expected canonical evidence: freeze binding v2; clean checkout detached/clean/0 branches/0 remotes; procedure boundary
local clone true and every external counter zero; receipt exact `test_count=881`, `executed_count=879`, `skip_count=2`,
exit 0. The six identity CLI options are required and poisoning any one must reject.

- [ ] **Step 3: Reverify and install only the exact evidence files**

Run `verify_evidence_package(..., replay_receipt=True)` inside the clone with the six explicit identities and require
all three booleans true. Generate custom one-line patches for binding, manifest and receipt; update the handoff/root3
with `apply_patch`. Require exact-seven paths, runtime/tests/Task8.8/Task9/generator/starter/benchmark zero, then commit
`docs(stage-d): record e4 local source evidence`, sole parent `TASK9_FREEZE_COMMIT`.

```bash
( cd "$clone_root/repo" && python3 - \
  "$TASK9_FREEZE_COMMIT" "$TASK9_FREEZE_TREE" \
  "$TASK9_SCOPE_BASE_COMMIT" "$TASK9_SCOPE_BASE_TREE" \
  "$TASK8_8_REVIEWED_COMMIT" "$TASK8_8_REVIEWED_TREE" \
  "$round_dir/binding.json" "$round_dir/manifest.json" "$round_dir/receipt.json" <<'PY' ) \
  >"$round_dir/raw/verify-package.json"
from pathlib import Path
import json, sys
from docs.evidence.stage_d_e4_clean_source_verifier import verify_evidence_package
fc, ft, sc, st, bc, bt, binding, manifest, receipt = sys.argv[1:]
result = verify_evidence_package(
    Path.cwd(), binding_path=Path(binding), manifest_path=Path(manifest), receipt_path=Path(receipt),
    replay_receipt=True, freeze_commit=fc, freeze_tree=ft, scope_base_commit=sc,
    scope_base_tree=st, baseline_commit=bc, baseline_tree=bt,
)
assert result == {"binding_verified": True, "source_manifest_verified": True, "test_receipt_verified": True}
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
PY
```

- [ ] **Step 4: Produce and review the exact-four source review child**

Build canonical `stage_d_e4_clean_source_evidence_review_v1` from the committed evidence blobs. Require verdict PASS,
Critical/High `0/0`, unresolved empty, `eligible_to_request_separate_push_authorization=true`,
`push_authorized=false`, `external_actions_performed=false`; bind evidence and freeze pairs plus all closure/receipt
digests. Install only that JSON and root3 with `apply_patch`, commit
`docs(stage-d): record e4 local source review` with sole parent the evidence commit, and freeze the C4 packet.

A fresh source/evidence review must return `0/0/0`; neither child is pushed here. C4 effects remain all zero.

---

### Task 6 (C5): Publish the reviewed source once and prove the remote bytes

**Files:**

- Replace in evidence-only child: `docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json`
- Create ignored: operator packet, remote clone, object manifest, raw receipts and review report under C5 packet
- Do not modify root3, runtime, tests, prior evidence, artifacts, starter-pack or benchmark in the review child

**Interfaces:**

- Consumes: reviewed executable source `TASK10_REVIEWED_SOURCE_COMMIT/TREE` and a fresh user authorization naming
  `origin`, `ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git`, `refs/heads/main`, starting remote OID
  and exact source OID.
- Produces: `TASK11_PUSHED_COMMIT/TREE` equal to the reviewed local source, plus unpushed
  `TASK11_REVIEW_COMMIT/TREE` exact-one status-`M` evidence child.

- [ ] **Step 1: Freeze the exact push authorization and fast-forward preflight**

```bash
test "$(git rev-parse HEAD)" = "$TASK10_REVIEWED_SOURCE_COMMIT"
test "$(git config --get remote.origin.url)" = \
  ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git
remote_line="$(git ls-remote --heads origin refs/heads/main)"
test "$(printf '%s\n' "$remote_line" | wc -l)" -eq 1
TASK11_STARTING_REMOTE_OID="${remote_line%%[[:space:]]*}"
git merge-base --is-ancestor "$TASK11_STARTING_REMOTE_OID" "$TASK10_REVIEWED_SOURCE_COMMIT"
```

Write `operator-packet.json` with remote/ref/URL, starting OID, source commit/tree, force false, one-push cap and all
other effects zero; hash it. Stop and request fresh authorization if the observed starting OID is not the authorized
OID. A broad implementation approval cannot substitute for this exact network mutation authorization.

- [ ] **Step 2: Perform exactly one non-force push**

```bash
git push --no-force origin "$TASK10_REVIEWED_SOURCE_COMMIT:refs/heads/main"
remote_after="$(git ls-remote --heads origin refs/heads/main)"
test "${remote_after%%[[:space:]]*}" = "$TASK10_REVIEWED_SOURCE_COMMIT"
TASK11_PUSHED_COMMIT="$TASK10_REVIEWED_SOURCE_COMMIT"
TASK11_PUSHED_TREE="$TASK10_REVIEWED_SOURCE_TREE"
```

No retry or force is permitted. A changed tip after failure is an external blocker, not permission for a second push.

- [ ] **Step 3: Verify a fresh remote clone and its object manifest**

Clone the exact remote/ref into a fresh C5 packet directory, detach at the pushed OID, delete local branch and remote,
and require clean/branchless/remote-free. Re-run Task10 package verification there with explicit six identities. Build
the allowed object manifest from literal
`git rev-list --objects "$TASK11_STARTING_REMOTE_OID..$TASK11_PUSHED_COMMIT"`; for each unique OID record
`oid NUL type NUL size NUL path LF`, sorted bytewise, and bind exact object count, commit count and SHA-256.

```bash
git -C "$remote_clone" rev-list --objects \
  "$TASK11_STARTING_REMOTE_OID..$TASK11_PUSHED_COMMIT" >"$round_dir/raw/rev-list.txt"
python3 - "$remote_clone" "$round_dir/raw/rev-list.txt" "$round_dir/object-manifest.bin" <<'PY'
from pathlib import Path
import subprocess, sys
repo, source, target = sys.argv[1:]
rows = []
for line in Path(source).read_text(encoding="utf-8").splitlines():
    oid, _, path = line.partition(" ")
    kind = subprocess.check_output(["git", "-C", repo, "cat-file", "-t", oid], text=True).strip()
    size = subprocess.check_output(["git", "-C", repo, "cat-file", "-s", oid], text=True).strip()
    rows.append(oid.encode() + b"\0" + kind.encode() + b"\0" + size.encode() + b"\0" + path.encode() + b"\n")
payload = b"".join(sorted(set(rows)))
assert len(payload.splitlines()) == len(rows) == len(set(rows))
Path(target).write_bytes(payload)
PY
git -C "$remote_clone" rev-list --count \
  "$TASK11_STARTING_REMOTE_OID..$TASK11_PUSHED_COMMIT" >"$round_dir/commit-count.txt"
sha256sum "$round_dir/object-manifest.bin" >"$round_dir/object-manifest.sha256"
```

- [ ] **Step 4: Commit the exact-one remote review child without pushing it**

After fresh remote review `0/0/0`, build canonical `stage_d_e4_remote_source_review_v1`: exact start/pushed OIDs,
remote/ref/URL, Task10 evidence pair, Task9 freeze pair, object/commit counts, `fast_forward=true`,
`force_push=false`, `push_performed=true`, `remote_clone_verified=true`, verdict PASS, unresolved empty, findings 0/0,
all host/Authority/provider/model/Canary/Screen counters zero. Its `remote_tip` and `local_review` fields equal the
pushed pair, never the child.

Apply a one-line custom patch, commit `docs(stage-d): record e4 remote source review` with sole parent pushed source,
and require raw diff exactly one `M` path, 100644 in both trees, old/new blob and digest unequal, no A/D/R/C. Do not
push this evidence child.

---

### Task 7 (C6): Re-run full0 from pushed bytes and hand off to packet construction

**Files:**

- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: detached full0/security/compile/provenance logs and C6 packet

**Interfaces:**

- Consumes: `TASK11_PUSHED_COMMIT/TREE`, evidence-only `TASK11_REVIEW_COMMIT/TREE`.
- Produces: reviewed exact-three handoff commit; no packet install or external effect.

- [ ] **Step 1: Run the exact pushed source from a detached local clone**

Clone locally with `--no-local --no-hardlinks --no-checkout`, remove remote/branch, detach at pushed source. Run full
discovery once with deterministic environment and require exit 0, exactly one `Ran 881`, exactly one
`OK (skipped=2)`, no FAIL/ERROR. Run security modules, Python compile, side-effect counters and Task8.8/9/10/11 raw
provenance recomputation. Require the evidence-only child has sole parent pushed source and exact-one review diff.

```bash
round_dir="$packet_root/C6/R0"
mkdir -p "$round_dir/raw"
set +e
( cd "$pushed_clone" && python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' ) \
  >"$round_dir/raw/full.log" 2>&1
full_exit=$?
( cd "$pushed_clone" && python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations ) \
  >"$round_dir/raw/security.log" 2>&1
security_exit=$?
set -e
printf '%s\n' "$full_exit" >"$round_dir/raw/full.exit"
printf '%s\n' "$security_exit" >"$round_dir/raw/security.exit"
python3 - \
  "$round_dir/raw/full.log" "$round_dir/raw/full.exit" 881 'OK (skipped=2)' \
  "$round_dir/raw/security.log" "$round_dir/raw/security.exit" 56 OK <<'PY'
from pathlib import Path
import re, sys
for index in range(1, len(sys.argv), 4):
    log, exit_file, count, summary = sys.argv[index:index+4]
    text = Path(log).read_text(encoding="utf-8")
    assert Path(exit_file).read_text().strip() == "0"
    assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == [count]
    assert re.findall(r"^(?:OK(?: \(skipped=[0-9]+\))?|FAILED \(.+\))$", text, re.MULTILINE) == [summary]
    assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C6 full/security parser PASS")
PY
( cd "$pushed_clone" && python3 - <<'PY' ) >"$round_dir/raw/compile.log"
from pathlib import Path
for path in sorted(Path("tools/ghb_phase1b").rglob("*.py")):
    compile(path.read_bytes(), str(path), "exec")
print("compile PASS")
PY
python3 - "$pushed_clone" "$TASK9_FREEZE_COMMIT" "$TASK9_FREEZE_TREE" \
  "$TASK9_SCOPE_BASE_COMMIT" "$TASK9_SCOPE_BASE_TREE" \
  "$TASK8_8_REVIEWED_COMMIT" "$TASK8_8_REVIEWED_TREE" \
  "$TASK10_BINDING" "$TASK10_MANIFEST" "$TASK10_RECEIPT" <<'PY' \
  >"$round_dir/raw/provenance.json"
from pathlib import Path
import json, sys
repo, fc, ft, sc, st, bc, bt, binding, manifest, receipt = sys.argv[1:]
sys.path.insert(0, repo)
from docs.evidence.stage_d_e4_clean_source_verifier import verify_evidence_package
result = verify_evidence_package(
    Path(repo), binding_path=Path(binding), manifest_path=Path(manifest), receipt_path=Path(receipt),
    replay_receipt=False, freeze_commit=fc, freeze_tree=ft, scope_base_commit=sc,
    scope_base_tree=st, baseline_commit=bc, baseline_tree=bt,
)
assert result == {"binding_verified": True, "source_manifest_verified": True, "test_receipt_verified": True}
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
PY
```

The six keyword identities are required by the reviewed C1 verifier API. Missing parameters or a different future
signature stops C6 rather than falling back to defaults. Hash the raw files and require every non-push external effect
counter zero.

- [ ] **Step 2: Commit and review exact-three handoff**

Update root3 only, naming pushed and review pairs separately and keeping Task12 install/host/Authority blocked. Run the
combined docs gate and commit `docs(stage-d): hand off reviewed source to Task12`, sole parent the unpushed Task11 review
child. Require exact-three paths and all executable/evidence/artifact bytes zero. Freeze C6 packet and obtain readiness
review `0/0/0`.

```bash
git add -- task_plan.md findings.md progress.md
git commit -m 'docs(stage-d): hand off reviewed source to Task12'
C6_HANDOFF_COMMIT="$(git rev-parse HEAD)"
C6_HANDOFF_TREE="$(git rev-parse HEAD^{tree})"
test "$(git rev-parse HEAD^)" = "$TASK11_REVIEW_COMMIT"
test "$(git log -1 --format=%s)" = 'docs(stage-d): hand off reviewed source to Task12'
test "$(git diff-tree --no-commit-id --name-only -r HEAD | LC_ALL=C sort)" = \
  $'findings.md\nprogress.md\ntask_plan.md'
require_pair "$C6_HANDOFF_COMMIT" "$C6_HANDOFF_TREE"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

The C6 review report binds this pair, sole parent, exact-three set, pushed/review pairs and `0/0/0`. C7 rejects a
missing, different or unreviewed handoff; this handoff is an operational predecessor only and is not added to the
fixed 27-field admission packet.

---

### Task 8 (C7): Build and independently review the immutable Task12 packet

**Files:**

- Create only outside checkout: canonical `task12-release-packet.json`, host-fact transcript, packet manifest,
  negative-matrix logs and review report
- Do not install `/etc/ghb-stage-d/e4-fixed-root`, host binding, packet digest pin or fixed-root sidecar

**Interfaces:**

- Consumes: reviewed `C6_HANDOFF_COMMIT/TREE`, pushed pair, evidence-only Task11 review pair, Task9/10 evidence, and
  read-only operator-supplied stable host facts for one normalized fixed root and Authority socket.
- Produces: reviewed canonical 27-field packet bytes and digest. Effects remain zero.

- [ ] **Step 1: Acquire and freeze exact non-secret host facts read-only**

```bash
require_pair "$C6_HANDOFF_COMMIT" "$C6_HANDOFF_TREE"
test "$(git rev-parse "$C6_HANDOFF_COMMIT^")" = "$TASK11_REVIEW_COMMIT"
test "$(git diff-tree --no-commit-id --name-only -r "$C6_HANDOFF_COMMIT" | LC_ALL=C sort)" = \
  $'findings.md\nprogress.md\ntask_plan.md'
python3 - "$C6_REVIEW_REPORT" "$C6_HANDOFF_COMMIT" "$C6_HANDOFF_TREE" <<'PY'
import json, sys
value = json.load(open(sys.argv[1], encoding="utf-8"))
assert value["verdict"] == "PASS"
assert [value[k] for k in ("critical_findings", "high_findings", "medium_findings")] == [0,0,0]
assert value["reviewed_commit_oid"] == sys.argv[2]
assert value["reviewed_tree_oid"] == sys.argv[3]
PY
```

Require operator input for normalized absolute fixed root, repository UID/GID, Authority socket absolute path,
expected peer UID/GID, reviewed Authority contract digest, host-binding digest and lock-before revision/self-digest.
Read-only probes must prove repository/fixed-root directories are nonsymlink, repository not group/world writable,
fixed-root mode 0700 and stable device/inode/owner/group, and socket is a real nonsymlink Unix socket mode 0660 with
the fixed service owner/group. No secret bytes enter the packet or report. Missing or mutable facts stop C7.

Freeze those non-secret literals in `$C7_PACKET_DIR/host-pins.json`, then build the production-required exact 21-field
host binding from held descriptors without installing it:

```bash
test -f "$C7_PACKET_DIR/host-pins.json"
python3 - "$repo_root" "$APPROVED_FIXED_ROOT" "$AUTHORITY_SOCKET_PATH" \
  "$C7_PACKET_DIR/host-pins.json" "$C7_PACKET_DIR/e4-task12-host-binding.json" <<'PY'
from pathlib import Path
import json, os, stat, sys
from tools.ghb_phase1b.authority_deployment import (
    _TASK12_HOST_FIELDS, _rebuild_task12_host_binding, _validate_task12_host_binding,
)
repo, fixed, socket, pins_path, output = map(Path, sys.argv[1:])
pins = json.loads(pins_path.read_text(encoding="utf-8"))
assert set(pins) == {
    "authority_socket_group_id", "authority_socket_mode", "authority_socket_owner_id",
    "authority_socket_path", "expected_authority_peer_gid", "expected_authority_peer_uid",
    "fixed_root_path", "repository_root_path",
}
assert pins["fixed_root_path"] == str(fixed.resolve(strict=True))
assert pins["repository_root_path"] == str(repo.resolve(strict=True))
assert pins["authority_socket_path"] == str(socket)
socket_info = os.lstat(socket)
assert stat.S_ISSOCK(socket_info.st_mode) and not stat.S_ISLNK(socket_info.st_mode)
assert stat.S_IMODE(socket_info.st_mode) == 0o660
assert socket_info.st_uid == pins["authority_socket_owner_id"]
assert socket_info.st_gid == pins["authority_socket_group_id"]
flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
repo_fd = os.open(repo, flags); fixed_fd = os.open(fixed, flags)
try:
    value = _rebuild_task12_host_binding(
        repository_fd=repo_fd, fixed_root_fd=fixed_fd, socket_path=socket, pins=pins
    )
finally:
    os.close(fixed_fd); os.close(repo_fd)
assert set(value) == set(_TASK12_HOST_FIELDS) and len(value) == 21
payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
assert _validate_task12_host_binding(canonical_bytes=payload) == value
Path(output).write_bytes(payload)
PY
```

- [ ] **Step 2: Build the exact 27-field canonical packet outside Git**

Construct this exact key set and no other key:

```python
PACKET_FIELDS = (
    "approved_fixed_root", "authority_contract_digest", "authority_socket_path",
    "expected_authority_peer_gid", "expected_authority_peer_uid", "freeze_commit_oid",
    "freeze_tree_oid", "host_binding_digest", "lock_before_revision",
    "lock_before_self_digest", "pushed_commit_oid", "pushed_tree_oid", "record_type",
    "repository_gid", "repository_uid", "runtime_digest", "schema_version", "self_digest",
    "source_digest", "task10_binding_digest", "task11_review_commit_oid",
    "task11_review_digest", "task11_review_tree_oid", "task9_canary_header_file_digest",
    "task9_screen_header_file_digest", "task9_screen_schedule_file_digest",
    "task9_source_freeze_file_digest",
)
```

`record_type=stage_d_e4_task12_release_packet_v1`, schema 1. Derive every Git/evidence/artifact digest from raw named
blobs in the pushed or review trees, reconstruct `source_digest` from raw production Git objects, and take
`runtime_digest` only from the independently validated Task9 post-switch closure. Compute `self_digest` after removing
only itself; bytes are compact sorted canonical UTF-8 without LF. Call production
`_validate_task12_release_packet(value, canonical_bytes=payload)` in a detached pushed-source checkout and require the
returned mapping equals the constructed value.

The derived non-secret input file contains the other 26 fields and nothing else; create the final bytes with this
exact command, binding the fresh exact21 host record and the reviewed C6 handoff in the external manifest only:

```bash
python3 - "$C7_PACKET_DIR/packet-derived-inputs.json" \
  "$C7_PACKET_DIR/e4-task12-host-binding.json" \
  "$C7_PACKET_DIR/task12-release-packet.json" <<'PY'
from pathlib import Path
import json, sys
from tools.ghb_phase1b.authority_deployment import (
    _TASK12_PACKET_FIELDS, _execution_state_digest, _validate_task12_host_binding,
    _validate_task12_release_packet,
)
inputs_path, host_path, output_path = map(Path, sys.argv[1:])
value = json.loads(inputs_path.read_text(encoding="utf-8"))
assert set(value) == set(_TASK12_PACKET_FIELDS) - {"self_digest"}
assert value["record_type"] == "stage_d_e4_task12_release_packet_v1"
assert value["schema_version"] == 1
host_bytes = host_path.read_bytes()
host = _validate_task12_host_binding(canonical_bytes=host_bytes)
assert value["host_binding_digest"] == host["self_digest"]
value["self_digest"] = _execution_state_digest(value)
payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
assert _validate_task12_release_packet(value, canonical_bytes=payload) == value
output_path.write_bytes(payload)
PY
```

- [ ] **Step 3: Run independent packet and mutation review**

Independently reconstruct all 27 leaves, the exact 21-field host record and packet pin relation. Mutation matrix must
reject every missing/unknown/type/NFC/canonical/path/OID/digest/owner/mode/root/socket/peer/Task10/Task11/Task9/source/
runtime inconsistency and every self-consistent replacement. Require install, Authority, socket connection, provider,
model, Canary, Screen, sudo and deletion counters zero. Freeze the C7 packet directory and obtain `0/0/0`; its digest
is the sole C8 input.

Run the frozen source's current four named negative/shape contracts with a literal parser; these tests are supporting
coverage, while the independent actual-host reconstruction above is the acceptance source:

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_schema_version_requires_exact_builtin_int \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_and_root_binding_share_one_held_descriptor \
  tools.ghb_phase1b.tests.test_authority_deployment_cli.AuthorityDeploymentCliTests.test_e4_initial_release_cli_is_the_only_noninjectable_release_surface \
  >"$C7_PACKET_DIR/raw/packet-negative.log" 2>&1
negative_exit=$?
set -e
printf '%s\n' "$negative_exit" >"$C7_PACKET_DIR/raw/packet-negative.exit"
python3 - "$C7_PACKET_DIR/raw/packet-negative.log" "$C7_PACKET_DIR/raw/packet-negative.exit" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
assert Path(sys.argv[2]).read_text().strip() == "0"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["4"]
assert re.findall(r"^OK$", text, re.MULTILINE) == ["OK"]
assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C7 packet negative matrix PASS")
PY
```

`commands.json` records the literal Python argv above, cwd/env and all read-only Git/stat inputs. `manifest.json`
binds `C6_HANDOFF_COMMIT/TREE`, its review digest, pushed/review pairs, the exact27 packet SHA-256/self-digest and
exact21 host-binding SHA-256/self-digest. `sha256sum -c SHA256SUMS` and a second independent raw reconstruction must
pass before review; effect counters remain exact zero.

---

### Task 9 (C8): Install the reviewed packet and publish Task12 initial release

**Files:**

- Create tracked evidence: `docs/evidence/stage-d-e4-task12-authority-release.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Host writes limited to the reviewed fixed-root sidecar and the three exact immutable root-owned pin files

**Interfaces:**

- Consumes: reviewed C7 packet plus exact21 host-binding bytes/digests and a fresh exact user authorization naming host,
  fixed root, all four destination paths, Authority service and the single initial-release command.
- Produces: reviewed same-root dual-ledger/v2 initial release; Canary selected/open with zero calls, Screen dormant/
  unopened/null, then STOP.

- [ ] **Step 1: Revalidate authorization and immutable inputs immediately before write**

Re-read C7 SHA256SUMS; verify deployed checkout equals pushed OID/tree; verify repository/fixed-root/socket/peer facts and
Authority contract; prove no existing sidecar/alternate packet and source worktree clean. Re-run frozen Task12P focused
tests and read-only negative matrix. Any drift stops before install; no source repair is allowed on the frozen tree.

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_initial_release_is_one_candidate_and_screen_is_byte_identical \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_every_initial_release_crash_prefix_replays_one_candidate_or_fails_closed \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_active_state_v2_is_exact_46_and_initial_release_values_are_closed \
  tools.ghb_phase1b.tests.test_authority_deployment_cli.AuthorityDeploymentCliTests.test_e4_initial_release_cli_is_the_only_noninjectable_release_surface \
  >"$C8_PACKET_DIR/raw/prewrite-focused.log" 2>&1
focused_exit=$?
set -e
printf '%s\n' "$focused_exit" >"$C8_PACKET_DIR/raw/prewrite-focused.exit"
python3 - "$C8_PACKET_DIR/raw/prewrite-focused.log" "$C8_PACKET_DIR/raw/prewrite-focused.exit" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
assert Path(sys.argv[2]).read_text().strip() == "0"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["4"]
assert re.findall(r"^OK$", text, re.MULTILINE) == ["OK"]
assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C8 prewrite focused PASS")
PY
```

- [ ] **Step 2: Atomically install only the four reviewed files**

Install the reviewed canonical packet as `<fixed_root>/task12-release-packet.json`, regular single-link owner/group
exact mode 0600. Install the same normalized fixed-root path plus LF at `/etc/ghb-stage-d/e4-fixed-root`, and the exact
packet `self_digest` plus LF at `/etc/ghb-stage-d/completion-authority.task12-packet-digest`, using the separately
reviewed narrow host procedure. Install the C7 exact21 canonical bytes at
`/etc/ghb-stage-d/e4-task12-host-binding.json`, root:root mode 0444, regular nonsymlink single-link. Re-read all four
descriptor-bound bytes and metadata; rebuild the exact21 record from newly held repository/fixed-root descriptors plus
the live socket and require byte equality/self-digest equality with both packet `host_binding_digest` and C7 manifest.
Verify the different-UID Authority service loads the same packet digest before release. Any sudo or replacement command
requires its own immediately preceding review.

The narrow operator packet must list exact source/destination/hash/owner/group/mode for all four and one pre-reviewed
atomic install argv. Immediately before that argv:

```bash
( cd "$C7_PACKET_DIR" && sha256sum -c SHA256SUMS )
test "$(sha256sum "$C7_PACKET_DIR/e4-task12-host-binding.json" | cut -d' ' -f1)" = \
  "$AUTHORIZED_HOST_BINDING_SHA256"
test "$(sha256sum "$C7_PACKET_DIR/task12-release-packet.json" | cut -d' ' -f1)" = \
  "$AUTHORIZED_PACKET_SHA256"
test "$AUTHORIZED_FIXED_ROOT_PIN" = /etc/ghb-stage-d/e4-fixed-root
test "$AUTHORIZED_PACKET_DIGEST_PIN" = /etc/ghb-stage-d/completion-authority.task12-packet-digest
test "$AUTHORIZED_HOST_BINDING_PATH" = /etc/ghb-stage-d/e4-task12-host-binding.json
```

The exact privileged install argv is host-procedure data, not inferred here: if the fresh authorization does not name
its literal argv and all four immutable inputs, C8 stops without sudo or host write.

- [ ] **Step 3: Execute the sole fixed CLI once**

```bash
set +e
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  e4-initial-release \
  --fixed-root "$APPROVED_FIXED_ROOT" \
  --output "$C8_PACKET_DIR/task12-initial-release-result.json" \
  >"$C8_PACKET_DIR/raw/initial-release.stdout" 2>"$C8_PACKET_DIR/raw/initial-release.stderr"
release_exit=$?
set -e
printf '%s\n' "$release_exit" >"$C8_PACKET_DIR/raw/initial-release.exit"
test "$release_exit" -eq 0
python3 - "$C8_PACKET_DIR/task12-initial-release-result.json" \
  "$C7_PACKET_DIR/task12-release-packet.json" <<'PY'
from pathlib import Path
import json, sys
from tools.ghb_phase1b.authority_deployment import _execution_state_digest, _validate_task12_release_packet
result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
packet_bytes = Path(sys.argv[2]).read_bytes()
packet = _validate_task12_release_packet(json.loads(packet_bytes), canonical_bytes=packet_bytes)
expected = {
    "active_state_self_digest", "authority_uid", "canary_conservative_model_call_count",
    "canary_ledger_head_self_digest", "canary_ledger_self_digest", "candidate_digest",
    "current_external_monotonic_head", "fixed_root_binding_digest",
    "previous_external_monotonic_head", "publication_status", "record_type", "schema_version",
    "screen_conservative_model_call_count", "screen_ledger_head_self_digest",
    "screen_ledger_self_digest", "self_digest", "task12_packet_digest",
}
assert set(result) == expected
assert result["record_type"] == "stage_d_e4_initial_release_result_v1"
assert result["schema_version"] == 1 and result["publication_status"] == "committed"
assert result["task12_packet_digest"] == packet["self_digest"]
assert result["canary_conservative_model_call_count"] == 0
assert result["screen_conservative_model_call_count"] == 0
assert result["self_digest"] == _execution_state_digest({**result, "self_digest": ""})
print("C8 initial release result parser PASS")
PY
```

The CLI has no packet/artifact/Authority/head/token/digest option. Require exact prior head, initial-release
prepare/commit/journal, packet/root/core/candidate relations and published full 46-field state. Canary is selected/open,
permit/issue/intent/marker null and counts 0; Screen is dormant/unopened, all permit fields null and counts 0; caps
1/40/41. Adapter/Popen/provider/network/model/Canary/Screen counters remain zero.

- [ ] **Step 4: Review, record and stop**

Obtain independent host/data/recovery review `0/0/0`, build closed non-secret release evidence, update root3 and commit
`docs(stage-d): record e4 authority release` with only evidence/root3 paths. STOP before Canary. C9 needs a separate
exact authorization even if C8 succeeds.

---

### Task 10 (C9): Execute exactly one Canary and hand off unopened Screen

**Files:**

- Create: `docs/evidence/stage-d-e4-task13-canary-result.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Runtime/tests/source remain byte-identical to pushed source

**Interfaces:**

- Consumes: reviewed C8 state at Canary head C1 and a fresh exact one-Canary authorization.
- Produces: one call/no retry, Canary closed, Screen first established as H0 unopened/null, independent review, STOP.

- [ ] **Step 1: Freeze and review the exact Canary operator packet**

Bind C8 result, current C1 head, Task9 Canary header, schedule, packet/fixed-root/host/Authority, exact authorization
packet/context/time, one slot, one trial root and command/function chain. The pre-action packet requires
`permit=null`, `permit_digest=null`, `issue_event=null`, `issue_event_digest=null`; it must not predict a future nonce,
envelope, issue head or signed bytes. Run frozen negative matrix:
foreign/expired/replayed/duck permit, wrong head/phase/schedule/header/host/root, generic first reserve, missing issue
event or effect before current-head checks must reject with effects zero. Focused tests must pass unchanged.

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_authorization.Task12AuthorizationAnchorTests.test_authorization_revalidates_current_anchor_before_issue_or_audit \
  tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_e4_first_reservation_boundary_calls_authorization_first \
  tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_live_boundary_revalidates_current_anchor_before_sealing_permit \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_full_v2_first_reservation_public_core_calls_exact_dual_owner \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_same_root_dual_ledgers_support_null_permit_and_canary_screen_handoff \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_full_v2_handoff_public_caller_calls_exact_dual_owner \
  tools.ghb_phase1b.tests.test_transport_canary.TransportCanaryTests.test_e4_runner_commits_reserved_ordinal_once_and_persists_three_records \
  tools.ghb_phase1b.tests.test_transport_canary.TransportCanaryTests.test_e4_runner_commits_preflight_failure_without_count_or_retry \
  >"$C9_PACKET_DIR/raw/focused.log" 2>&1
focused_exit=$?
set -e
printf '%s\n' "$focused_exit" >"$C9_PACKET_DIR/raw/focused.exit"
python3 - "$C9_PACKET_DIR/raw/focused.log" "$C9_PACKET_DIR/raw/focused.exit" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
assert Path(sys.argv[2]).read_text().strip() == "0"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["8"]
assert re.findall(r"^OK$", text, re.MULTILINE) == ["OK"]
assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C9 focused PASS")
PY
```

- [ ] **Step 2: Issue at C1 and reserve exactly once C1→C2**

Use fixed pinned Authority issue, verify and live-boundary seal. Call `reserve_e4_first_attempt` once with the reviewed
fixed root for both lock/ledger roots. Require durable issue event, exact envelope/domain/digests, head-free intent,
transition `reserve_first_e4_attempt`, commit-time validity and Authority head C2. Verify all crash prefixes; precommit
replays exact bytes, postcommit accepts only exact issue+commit history proof.

The only production entrypoints and literal keyword sets are:

```python
phase_permit = authorize_e4_first_reservation(
    authorization_packet=authorization_packet,
    validation_context=validation_context,
)
reserved = reserve_e4_first_attempt(
    phase_permit=phase_permit,
    lock_root=approved_fixed_root,
    ledger_root=approved_fixed_root,
    slot_id=canary_slot_id,
    evidence_root_digest=evidence_root.root_digest,
)
```

Only after both return does the append-only execution evidence record exact canonical envelope bytes/digest, durable
issue-event bytes/digest, C1/C2 heads, reserved ordinal and trial-root digest. The pre-action packet remains unchanged;
its SHA-256 is rechecked before the call and the execution record cannot be used to rewrite it.

- [ ] **Step 3: Execute exactly one `run_e4_transport_canary_v3` call**

Use the reserved ordinal and reviewed authorization/context/time/root inputs. Require report v3, transport receipt v2,
egress receipt v3, committed ledger binding, conservative/model call count exactly 1, no retry/replacement and no
second permit consumption. Any ambiguous invocation-start state stops and counts conservatively; it is never retried.

```python
result = run_e4_transport_canary_v3(
    adapter=command_adapter,
    phase_permit=phase_permit,
    authorization_packet=authorization_packet,
    validation_context=validation_context,
    verification_time_utc=verification_time_utc,
    lock_root=approved_fixed_root,
    ledger_root=approved_fixed_root,
    evidence_root=evidence_root,
    source_root=pushed_source_root,
)
```

`commands.json` records the operator executable argv used to construct `command_adapter` plus all exact JSON/root/time
input paths; `result.passed`, receipt/report validators, ledger ordinal/count and invocation counter are parsed before
any close. Adapter invocation count must be exactly one regardless of result.

- [ ] **Step 4: Close Canary, hand off and stop**

Only a terminal committed Canary attempt with conservative count exactly one may call
`close_execution_phase(root=approved_fixed_root, experiment_generation=E4, authorization_phase="canary")`, then
`handoff_canary_to_screen(root=approved_fixed_root, experiment_generation=E4, screen_schedule_slots=slots,
screen_schedule_digest=digest)`. Screen becomes H0 for the first time, unopened, null
permit/event/intent/marker, prior generation count 1, Screen cap 40, generation cap 41. Obtain Canary/handoff review
`0/0/0`, commit closed non-secret result/root3 as `docs(stage-d): record e4 canary result`, then STOP.

---

### Task 11 (C10): Persist Screen risk/issuance authorization without opening Screen

**Files:**

- Create: `docs/evidence/stage-d-e4-task14-screen-admission.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed C9 H0 state and fresh authorization for risk/issuance admission only.
- Produces: reviewed short-lived admission record; Screen remains H0/unopened/null; STOP.

- [ ] **Step 1: Build and validate the bounded admission record**

Bind exact host/header/schedule/H0/packet/Authority and observation inputs. If provider backend/epoch is unavailable,
the only accepted claim is literal
`short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`; it does not fabricate provider
freshness. Missing/expired/wrong-host/header/schedule authorization rejects.

```python
risk = build_screen_operator_risk_acceptance(
    collector_identity_digest=collector_identity_digest,
    operator_identity_digest=operator_identity_digest,
    reviewer_identity_digest=reviewer_identity_digest,
    collected_at_utc=collected_at_utc,
    accepted_at_utc=accepted_at_utc,
    not_after_utc=not_after_utc,
    raw_nonsecret_artifact_digest=raw_nonsecret_artifact_digest,
    acquisition_record_digest=acquisition_record_digest,
    review_record_digest=review_record_digest,
    bindings=exact_thirteen_digest_bindings,
)
verified = verify_operator_risk_acceptance(
    risk,
    now_utc=verification_time,
    expected_authorization_phase="screen",
    expected_bindings=exact_thirteen_digest_bindings,
)
assert verified == risk
```

C10 runs the frozen validator in a read-only Python process with literal input/result paths in `commands.json`. Its
effect parser diffs all Authority/lock/Canary/Screen bytes before
and after and requires equality plus provider/model/network/socket/permit/issue/open/reserve counters zero.

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_operator_risk_acceptance \
  tools.ghb_phase1b.tests.test_provider_evidence \
  >"$C10_PACKET_DIR/raw/risk-contract.log" 2>&1
risk_exit=$?
set -e
printf '%s\n' "$risk_exit" >"$C10_PACKET_DIR/raw/risk-contract.exit"
python3 - "$C10_PACKET_DIR/raw/risk-contract.log" "$C10_PACKET_DIR/raw/risk-contract.exit" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
assert Path(sys.argv[2]).read_text().strip() == "0"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["21"]
assert re.findall(r"^OK$", text, re.MULTILINE) == ["OK"]
assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C10 risk contract PASS")
PY
```

- [ ] **Step 2: Prove this milestone has no execution capability**

Negative matrix must reject open, issue, verify, seal, issue-event, envelope, intent, journal, marker, reservation,
head/count/ledger mutation and all provider/model/network effects. Re-read Screen H0/unopened/null after the check.

- [ ] **Step 3: Commit reviewed admission and stop**

Persist only the signed short-lived risk/issuance record in the approved evidence root. Obtain review `0/0/0`, create
closed tracked evidence/root3 commit `docs(stage-d): record e4 screen admission`, and STOP. No Screen permit exists;
C11 requires a separate exact Screen40 authorization.

---

### Task 12 (C11): Open Screen, execute at most 40 calls and mandatory stop

**Files:**

- Create: `docs/evidence/stage-d-e4-task15-screen-shadow-result.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- No runtime/test/source modification

**Interfaces:**

- Consumes: reviewed C10 admission, H0 unopened/null state, reviewed `TASK9_FREEZE_COMMIT/TREE` whose public
  `coordinator.run_screen` is the CS-reviewed `run_e4_screen_attempt_candidate_v1`, and fresh exact Screen40
  authorization.
- Produces: reviewed Screen shadow result with at most 40 Screen and 41 total Generation calls, then mandatory STOP.

- [ ] **Step 1: Freeze the Screen40 operator packet and negative matrix**

Bind Task9 exact schedule/header/source, C10 admission, host/Authority/fixed root, H0 state, 40 ordered slots, trial roots,
replacement policy and exact authorization. Reject permit at H0, pre-open permit after open, combined open+issue,
caller head/clock/verifier, open replay/fork and any downstream effect before H1. Frozen focused suites must pass.

The packet contains the exact adapter argv, 40 ordered slot IDs/trial IDs, fixed root, evidence generation root,
authorization/context paths, verification times and max caps. It binds no future permit/envelope/event. It binds the
reviewed CS candidate/recovery signatures below by raw pushed-source identity; neither exposes injectable
Authority/head/clock/phase/slot/parser/verifier seams:

```python
open_execution_phase(root=approved_fixed_root, experiment_generation=E4, authorization_phase="screen")
authorize_e4_first_reservation(authorization_packet=authorization_packet, validation_context=validation_context)
reserve_e4_first_attempt(
    phase_permit=phase_permit, lock_root=approved_fixed_root, ledger_root=approved_fixed_root,
    slot_id=slots[0], evidence_root_digest=evidence_roots[0].root_digest,
)
reserve_bound_e4_attempt(
    lock_root=approved_fixed_root, ledger_root=approved_fixed_root,
    slot_id=slot_id, evidence_root_digest=evidence_root.root_digest, replacement_of=replacement_of,
)
run_e4_screen_attempt_candidate_v1(
    *, adapter: CommandAdapter, phase_permit: E4PhasePermit,
    authorization_packet: Mapping[str, object], validation_context: Mapping[str, object],
    verification_time_utc: str, lock_root: Path, ledger_root: Path,
    evidence_root: TrialEvidenceRoot, source_root: Path,
) -> E4ScreenAttemptResult
recover_e4_screen_attempt_evidence_v1(
    *, ledger_root: Path, evidence_root: TrialEvidenceRoot, source_root: Path,
) -> E4ScreenAttemptResult
```

Run this fixed seven-method pre-action contract and parse exact success:

```bash
set +e
python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_all_eight_transitions_preserve_full_v2_and_nonselected_ledger \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_screen_40_and_generation_41_caps_reject_the_next_counted_call \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_only_proven_pre_popen_failure_gets_one_replacement_and_never_a_third_attempt \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_outstanding_reservations_cannot_overbook_crash_recovery_capacity \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_validation_failure_is_retained_but_never_replacement_eligible \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations.E4PhaseSecurityMutationTests.test_crash_recovery_counts_uncertain_invocation_and_never_replaces_it \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations.E4PhaseSecurityMutationTests.test_ledger_cross_permit_restart_crash_replacement_caps_and_close \
  >"$C11_PACKET_DIR/raw/focused.log" 2>&1
focused_exit=$?
set -e
printf '%s\n' "$focused_exit" >"$C11_PACKET_DIR/raw/focused.exit"
python3 - "$C11_PACKET_DIR/raw/focused.log" "$C11_PACKET_DIR/raw/focused.exit" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
assert Path(sys.argv[2]).read_text().strip() == "0"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["7"]
assert re.findall(r"^OK$", text, re.MULTILINE) == ["OK"]
assert not re.search(r"^(FAIL|ERROR): ", text, re.MULTILINE)
print("C11 focused PASS")
PY
```

- [ ] **Step 2: Perform open only, H0→H1**

Call the fixed `open_execution_phase` transaction once. Verify exact prepare/commit/journal/replay and H1 while permit,
issue event, intent, journal and marker fields remain null/absent. Do not issue in the open transaction.

- [ ] **Step 3: Issue at H1 and reserve first H1→H2**

At freshly verified H1, issue/verify/seal the exact Screen permit bound to C10. Call `reserve_e4_first_attempt`; require
the dedicated head-free intent, prepare/candidate, commit-time window, commit event and H2. Postcommit recovery accepts
only exact saved envelope+journal+candidate plus Authority issue-at-H1 and commit-H1→H2 history.

- [ ] **Step 4: Execute the bounded schedule**

Execute the first slot, then only `reserve_bound_e4_attempt` for later slots. Before every external call, reverify
current Authority/lock/ledger head at authorization, live-boundary and coordinator seams. Enforce Screen calls ≤40,
Generation calls ≤41, per-slot attempts ≤2, replacements ≤1 and replacement only when durable evidence proves the
original invocation never started. Stop immediately on uncertainty, drift, cap, invalid receipt, provider or host error;
no retry outside the preapproved replacement rule.

For each reserved attempt, call only the public selector and prove its identity before use:

```python
assert coordinator.run_screen is coordinator.run_e4_screen_attempt_candidate_v1
result = coordinator.run_screen(
    adapter=command_adapter,
    phase_permit=phase_permit,
    authorization_packet=authorization_packet,
    validation_context=validation_context,
    verification_time_utc=verification_time_utc,
    lock_root=approved_fixed_root,
    ledger_root=approved_fixed_root,
    evidence_root=evidence_root,
    source_root=pushed_source_root,
)
```

Do not substitute `run_e4_transport_canary_v3`, `run_authorized_screen`, a private adapter method or a callback wrapper.
After a committed attempt, if the final report/receipt is missing, call only
`recover_e4_screen_attempt_evidence_v1(ledger_root=..., evidence_root=..., source_root=pushed_source_root)`; recovery
has no adapter/permit and cannot invoke. For every result require one new terminal ledger attempt, one core/report/
receipt set, contiguous ordinal, invocation count delta at most one and exact cap values; never derive success from
loop index. The operator loop owns iteration and the one allowed proven-pre-Popen replacement; the candidate owns
exactly one attempt and never retries internally.

- [ ] **Step 5: Review, record and mandatory stop**

Branch on the parsed state. Only when actual Screen calls equal 40, all 40 attempts are terminal/committed, every V3
receipt and per-trial root validates, and total Generation calls equal 41 may call
`close_execution_phase(root=approved_fixed_root, experiment_generation=E4, authorization_phase="screen")`, validate
the closed result, obtain independent Screen review `0/0/0` and commit evidence/root3 as
`docs(stage-d): record e4 screen shadow result`.

On any earlier uncertainty, drift, invalid receipt, provider/host error, count below 40 or nonterminal attempt: do not
call close/finalize or any further Authority transition. Freeze append-only failure evidence plus before/current heads,
obtain independent failure review and mandatory STOP. In both branches do not claim or begin Formal, M1/M2, DEP,
probation or production.

---

## C0 R2 accepted-finding closure amendment

This amendment supersedes earlier C9--C11 prose wherever an operator command, aggregate-review order or CS negative
control differs. No tracked runtime owner is added: the only operator and validator bytes are ignored packet programs,
written with apply_patch and frozen before the authorization that names them.

### Frozen ignored program contract (H-01)

The complete source is the immutable packet file
.superpowers/sdd/2026-08-13-stage-d-e4-convergence-continuation/C0/R2/programs/stage_d_e4_operator_v1.py, SHA-256
d994f99ed797c71fff000f61adf95c5436f532c04ffe5f2320c2d13e60a2e25c. It is exact source, not a creation
instruction. It imports only these production public APIs: CommandAdapter, authorize_e4_first_reservation,
reserve_e4_first_attempt, reserve_bound_e4_attempt, run_e4_transport_canary_v3, open_execution_phase,
close_execution_phase, handoff_canary_to_screen, load_execution_ledger, verify_operator_risk_acceptance and
seal_trial_evidence_root; after CS/Task9 it imports only the public coordinator.run_screen selector and rejects it
unless its exact name is run_e4_screen_attempt_candidate_v1. It has positional operation c9|c10|c11|c11-close and
exactly --input PATH --result PATH; it has no callback, head, clock, verifier, parser, permit, phase, slot or arbitrary
callable CLI option.

Each C9/C10/C11 authorization names the program SHA-256, operation and every input path plus SHA-256: canonical
authorization packet, validation context, risk acceptance/bindings where applicable, fixed root, source root, adapter
argv/environment/limits, schedule/header, ordered slot IDs, ordered evidence roots/digests, result path and the
previous reviewed packet. C11 close authorization additionally names the frozen pre-close aggregate, independent review
result and this program SHA-256. The program mechanically compares every named input-path digest plus operation and
program digest with its exact operator authorization; a missing/different path or digest is a STOP before it starts.

Every commands.json operator row has literal argv
[python3,C0/R2/programs/stage_d_e4_operator_v1.py,OPERATION,--input,INPUT,--result,RESULT], cwd
/home/lsy/code/codex-workflow, environment LC_ALL=C,TZ=UTC,PYTHONDONTWRITEBYTECODE=1,PYTHONHASHSEED=0, exact
stdout/stderr/exit/result/parser paths and the program SHA. The parser reads exact result JSON and before/after
canonical ledger snapshots; it rejects nonzero exit, noncanonical/unknown/missing result or nonempty stderr and records
transition,before_head,after_head,phase_state,attempt_count,conservative_model_call_count,receipt_digests,
effect_counters,stop.

C9 asserts Canary open/0/0 before issue, open/1/1 after the single transport result, then Canary closed/1/1 and Screen
unopened/0/0 after handoff; it requires one result digest/receipt, one head advance per transition, only separately
authorized Authority/Canary/Screen transition counters nonzero and stop=mandatory. C10 asserts byte-equal before/after
Screen snapshots, unopened/0/0, null permit/event/intent/marker, all effect counters zero and stop=mandatory. C11
asserts H0 unopened/0/0, H1 open/0/0, H2 after first reserve, then open 40/40 with 40 unique selected slots, one
terminal committed attempt and validated receipt bundle per slot, total generation count 41, contiguous ordinals and
stop=await-review before close. Any mismatch, shortfall, invalid receipt, uncertain start, provider/host error or cap
breach writes a STOP result with no close call.

### C11 aggregate review before close (H-02)

The C11 c11 result is the exact pre-close aggregate: Screen remains open at H2 and contains the canonical ordered
40-slot terminal report/receipt/ledger-head digest array. Freeze its raw input, stdout, stderr, exit, result and parser
before independent review. The review receives that aggregate while Screen is open and must return exactly
critical=0,high=0,medium=0,verdict=PASS. Only that PASS plus a separate fresh close authorization binding aggregate
SHA-256, review-result SHA-256, program SHA-256 and all input paths can execute c11-close. The c11-close parser first
rechecks the open H2 aggregate and review equality, then permits one close_execution_phase; after it, it records and
verifies only closed/40/40 and the same receipt/count facts. Review failure, shortfall, invalid aggregate or changed
pre-close head is a mandatory STOP with no close call; no post-close state is a review prerequisite.

### CS forged-binding matrix (H-03)

CS method E4ScreenExecutionTests.test_phase_neutral_adapter_rejects_forged_phase_ordinal_call_index_and_evidence owns
this table. It is present in the new CS test file from the first RED byte, so the exact ten-method selection and
10/8F/0E RED parser remain unchanged: the eight missing-interface methods remain the only RED failures. Each negative
row has spies for CommandAdapter._run_core, execution_ledger.mark_invocation_started and adapter.subprocess.Popen;
each asserts its exact subTest id/message and all three counts equal zero.

| mutation | subTest id | exact message |
|---|---|---|
| phase | binding=phase | forged phase rejected before effects |
| ordinal | binding=ordinal | forged ordinal rejected before effects |
| call_index | binding=call_index | forged call index rejected before effects |
| source | binding=source | forged source rejected before effects |
| schedule | binding=schedule | forged schedule rejected before effects |
| evidence_root | binding=evidence_root | forged evidence root rejected before effects |
| ledger_digest | binding=ledger_digest | forged ledger digest rejected before effects |
| route_digest | binding=route_digest | forged route digest rejected before effects |
| permit | binding=permit | forged permit rejected before effects |
| callback | binding=callback | callback input rejected before effects |

The positive fake Screen row is binding=positive,message=fake Screen handoff is single and non-live. It uses one
deterministic fake core result and asserts one candidate-to-adapter handoff, one committed attempt, zero Popen calls,
zero socket connects and no real Authority/provider/model/Canary/Screen effect. The same ordered table, test source SHA
and parser SHA are copied into the CS packet manifest; the CS parser rejects a missing, reordered or differently
worded row.

### R2 command provenance (M-02)

C0 R2 uses one recorded literal wrapper argv for exactly one raw stdout/stderr/exit/result tuple. Wrapper and
Bash-fence parser source bytes live at programs/c0_r2_gate_v1.py and programs/bash_fence_parser_v1.py; commands.json
records paths and SHA-256 values. The gate wrapper mechanically checks candidate/tree/sole parent/subject, exact-four
names and modes, protected-zero, clean tracked/index, three root byte caps, Bash fence count, strict validator status,
traceability 17/17/17, migration complete/design, root-state final line and old R0/R1 SHA256SUMS digests. Its result
parser rejects any absent assertion or non-PASS value. R2 manifest binds the R1 packet SHA256SUMS digest.

## Requirement-to-task acceptance map

| design requirement | owning task | authoritative completion evidence |
|---|---|---|
| one operational authority and finite R0/R1/R2 | 0 | exact-four reviewed plan commit and C0 packet |
| real e4 Screen execution closure | 1 (CS) | exact-eight, RED 10/8F, 174/140/267+10/881 stale-envelope, review |
| raw selector/immutable H1 and exact C1 envelopes | 2 (C1) | exact-three RED 4/14, exact9, 38/140/267/42/881 packet and review |
| Task9 direct parent | 3 (C2) | exact-four docs commit and review |
| staged real switch/four artifacts/full0 | 4 (C3) | exact18 staged, exact25 commit, 881/OK/skip2, review |
| detached clean evidence | 5 (C4) | receipt 881/879/2, exact7+exact4, review |
| one non-force publication/remote proof | 6 (C5) | exact authorization, remote tip, clone/object manifest, exact-one review child |
| post-push full0/handoff | 7 (C6) | detached pushed 881/OK/skip2 and exact-three review |
| immutable Task12 packet | 8 (C7) | exact27 canonical packet, independent reconstruction, effects zero, review |
| same-root dual-ledger/v2 release | 9 (C8) | exact21 host install; Canary 0/open, Screen 0/unopened; STOP |
| one Canary | 10 (C9) | C1→C2, one invocation/no retry, H0 handoff, review; STOP |
| risk authorization only | 11 (C10) | H0/unopened/null unchanged, admission review; STOP |
| Screen40 | 12 (C11) | reviewed CS/Task9 public candidate; H0→H1→H2, ≤40/≤41, conditional close, STOP |

## Plan self-review checklist

- [x] Both approved designs map to the table above with no missing milestone or orphaned interface.
- [x] CS/C1/C3/C4 gates and their RED/GREEN/artifact parsers are mechanical; prose is not a PASS substitute.
- [x] C5/C8/C9/C10/C11 require distinct fresh authorizations; local PASS never broadens them.
- [x] Types, function names, record types and 27/21/46-field contracts match the reviewed successor design.
- [x] F196 is closed by CS: C3 switches `run_screen` to the reviewed exact candidate before freeze/push, and C11 binds
  that identity plus the non-invoking recovery signature.
- [x] Root3/status/report content never becomes packet provenance.
- [x] Every executable edit is test-first; every candidate has exact scope, protected-zero, packet and bounded review.
- [x] C11 closes only on exact40 terminal PASS evidence; every failure/shortfall branch leaves phase open and stops.
