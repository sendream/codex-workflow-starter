# Stage-D e4 Convergence Continuation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the reviewed Stage-D e4 source qualification, publication, Task12 release, one Canary and at most
40 Screen shadow calls under a finite review budget, then stop without inferring any later phase.

**Architecture:** One linear C0–C11 authority chain replaces the unexecuted tails of earlier plans. Each milestone
freezes one exact acceptance packet, receives R0 plus at most R1/R2, and either closes, narrows into a newly named
milestone, or blocks; local source/evidence work closes before any separately authorized external effect.

**Tech Stack:** Python 3 standard library, `unittest`, Git object plumbing, Bash, canonical JSON, SHA-256, repository
workflow validators and existing Stage-D Authority/ledger interfaces.

**Spec:** `docs/superpowers/specs/2026-08-13-stage-d-e4-convergence-continuation-design.md`

## Global Constraints

- Current plan base is commit `b6dae923d77db486e017606753ff41c816b1cbbe` / tree
  `59b4166f34db842ba51ec2c8d732b9bb49b88e6f`; the reviewed plan commit produced by Task 0 becomes the C1 scope base.
- Behavior remains governed by the pre-switch restoration design plus the reviewed Task12P and Screen Shadow specs;
  this plan changes operational sequencing, not protocol behavior.
- Milestones are strictly C0→C1→C2→C3→C4→C5→C6→C7→C8→C9→C10→C11. No later milestone starts early.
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
- Rejected commit `618b8c5b334c8691ace912bd26bda08554ee94e3` is non-ancestor historical root-cause evidence only. It consumes no C1
  review round and supplies no test, implementation, artifact or PASS input.
- Commit subjects are exact. Each milestone verifies sole parent, exact changed paths, modes/types, protected-zero and
  clean tracked/index state before claiming completion.

### Shared shell preflight

At the beginning of each local milestone, create no tracked helper. Run this block in the current shell and keep the
resolved values in the packet report:

```bash
set -euo pipefail
repo_root="$(git rev-parse --show-toplevel)"
test "$repo_root" = "/home/lsy/code/codex-workflow"
cd "$repo_root"
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain=v1 --untracked-files=no)"
packet_root="$repo_root/.superpowers/sdd/2026-08-13-stage-d-e4-convergence-continuation"
mkdir -p "$packet_root"
require_pair() {
  test "$#" -eq 2
  test "${#1}" -eq 40
  test "${#2}" -eq 40
  test "$(git rev-parse "$1^{tree}")" = "$2"
}
```

---

### Task 0 (C0): Commit and review the sole operational plan

**Files:**

- Create: `docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Test: repository traceability, authorization, migration, root-state and exact-scope validators

**Interfaces:**

- Consumes: user-approved design commit `b6dae923d77db486e017606753ff41c816b1cbbe`.
- Produces: reviewed `CONVERGENCE_PLAN_COMMIT/TREE`, the sole C1 direct parent and operational authority.

- [ ] **Step 1: Prove plan-only scope before commit**

```bash
test "$(git rev-parse HEAD)" = b6dae923d77db486e017606753ff41c816b1cbbe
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
python3 starter-pack/project/.agents/scripts/validate-traceability.py \
  --root . --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-review-authorization.py \
  --root . --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py \
  --root . --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json
starter-pack/scripts/verify-workflow-self-check.sh --root-state
```

Expected: all exit 0, traceability exact 17/17/17, snapshot `complete/design`, final line
`Workflow source self-check passed`; legacy archive warnings are recorded debt only.

- [ ] **Step 3: Commit exact four and freeze the review packet**

```bash
git add -- docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md \
  task_plan.md findings.md progress.md
git commit -m "docs(stage-d): plan convergent continuation"
test "$(git rev-parse HEAD^)" = b6dae923d77db486e017606753ff41c816b1cbbe
test "$(git log -1 --format=%s)" = "docs(stage-d): plan convergent continuation"
test "$(git diff-tree --no-commit-id --name-only -r HEAD | LC_ALL=C sort)" = "$expected"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
CONVERGENCE_PLAN_COMMIT="$(git rev-parse HEAD)"
CONVERGENCE_PLAN_TREE="$(git rev-parse HEAD^{tree})"
```

Populate the C0 R0 packet with the exact four-path diff, validator raw output, plan SHA-256, commit/tree and zero effect
counters. A fresh no-context Spec/Plan/Quality review must return Critical/High/Medium `0/0/0`. Only that disposition
sets `CONVERGENCE_PLAN_COMMIT/TREE` as reviewed and authorizes C1 R0; any finding follows R1/R2 without executable edits.

---

### Task 1 (C1): Harden raw selector evidence and refreeze Task8.8

**Files:**

- Modify: `tools/ghb_phase1b/frozen_inputs.py`
- Modify tests: `tools/ghb_phase1b/tests/test_frozen_inputs.py`,
  `tools/ghb_phase1b/tests/test_task9_freeze.py`,
  `docs/evidence/test_stage_d_e4_clean_source_verifier.py`
- Modify independent verifier: `docs/evidence/stage_d_e4_clean_source_verifier.py`
- Replace: `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`
- Modify status: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `CONVERGENCE_PLAN_COMMIT/TREE` as direct parent and Task1 restoration
  `79dc7f3adedce60d69c9d9c725798a036ee9e3ea` /
  `85c8b74c466b90e55d6de2ac733e1aa7d3effb03` as raw evidence source.
- Produces: reviewed `TASK8_8_REVIEWED_COMMIT/TREE`; exact nine-path commit subject
  `fix(stage-d): harden restored protocol refreeze`.

- [ ] **Step 1: Write only the exact-three test/oracle RED delta**

In `test_selector_record_requires_seven_immutable_owners_and_exact_four_changes`, use the existing temp Git fixture.
For each literal selector, leave its raw before/after payload equal, forge only its after closure SHA-256 to a different
valid lowercase digest, and require `FrozenInputError` matching `did not change`. Add the hidden immutable control with
the exact metadata and literal path:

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

Add four unchanged-selector controls to the existing Task9 method and four raw `_tree_blob` equality controls to the
existing Task10 verifier method. Do not yet add the GREEN-only Task9 `_assert_source` relation check.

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

- [ ] **Step 4: Rebuild the Task8.8 artifact twice and install exact bytes**

Generate once through production and once through the independent verifier into two fresh ignored files, using the
restoration commit/tree as raw source. Require byte-for-byte equality, canonical JSON with final newline, eleven owners,
seven immutable, four selectors and no self commit/tree identity. Generate a one-file custom patch and apply it with
`apply_patch`; never copy or seed the rejected candidate artifact.

- [ ] **Step 5: Run the fixed C1 acceptance ladder**

Run the same four FQNs as GREEN and require exit 0, `Ran 4`, `OK`, no header. Then run the affected set and require
`Ran 38 / OK (skipped=2)`, the security set and require `Ran 140 / OK`, and the exact nine-module inventory and require
counts `10,21,40,27,32,35,8,20,74`, total/unique `267/267`, SHA-256
`fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb`.

Run the three-module phase command exactly once and require exit 1, `Ran 42`,
`FAILED (failures=1, errors=1, skipped=2)`. Run full discovery exactly once and require exit 1, `Ran 871`, the same
terminal summary and exactly these two headers only:

```text
FAIL: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
ERROR: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
```

Capture raw hashes and verify network/push/host/Authority/socket/provider/model/Canary/Screen/sudo/deletion counters 0.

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
`fix(stage-d): harden restored protocol refreeze`, sole parent reviewed plan commit. Freeze the full packet and obtain
C1 R0 Spec/Quality `0/0/0`. R1/R2 inspect only accepted findings, repair diff and affected gates; Task9 remains blocked
until PASS.

---

### Task 2 (C2): Create the reviewed Task9 direct-parent authorization

**Files:**

- Create: `docs/superpowers/specs/2026-08-13-stage-d-e4-task9-scope-authorization.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**

- Consumes: reviewed `TASK8_8_REVIEWED_COMMIT/TREE`.
- Produces: reviewed `TASK9_SCOPE_BASE_COMMIT/TREE`, exact direct parent for C3.

- [ ] **Step 1: Write the exact docs-only authorization record**

The record names the reviewed Task8.8 pair; lists C3 exact25 paths verbatim; freezes the eleven assignment matrix,
exact18 staged inputs, four artifact names, exact RED FQN/header set derived in Task 3 Step 1 below, full
`871/OK/skipped=2`, protected-zero and subject/parent rules. It states executable/oracle/artifact writes none until its
fresh review passes and never embeds Task9's future commit/tree in a tracked artifact.

- [ ] **Step 2: Commit and review exact four docs**

Require changed paths equal the new authorization plus root3; executable/oracle/artifact/starter/benchmark bytes zero.
Run the combined docs gate, commit `docs(stage-d): authorize rebuilt e4 source freeze` with sole parent the reviewed
C1 commit, and obtain fresh Spec/Plan/Quality `0/0/0`. The resulting pair is `TASK9_SCOPE_BASE_COMMIT/TREE`; no C3 write
occurs before PASS.

---

### Task 3 (C3): Switch e3→e4 and rebuild the four Task9 artifacts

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
run_screen = run_e4_downstream_candidate_v3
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
test "$(git diff --cached --name-only "$TASK9_SCOPE_BASE_COMMIT" | sort -u | wc -l)" -eq 25
test -z "$(git diff --cached --name-status "$TASK9_SCOPE_BASE_COMMIT" | awk '$1 != "M" {print}')"
```

- [ ] **Step 5: Run GREEN, full0, security, compile and effect gates**

Run the ten-module command and require exit 0/no header. Run unfiltered discovery once and parse exact exit 0,
`Ran 871`, `OK (skipped=2)`, no FAIL/ERROR. Run security modules
`test_external_execution_lock`, `test_formal_hard_deny`, `test_stage_d_security_regressions`,
`test_e4_phase_security_mutations`; compile every `tools/ghb_phase1b/**/*.py`; validate both fresh and tracked artifact
directories. Require network/push/host/Authority/socket/provider/model/Canary/Screen/sudo/deletion counters zero.

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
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
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' >"$round_dir/raw/full.log" 2>&1
test "$(grep -Ec '^Ran 871 tests? in ' "$round_dir/raw/full.log")" -eq 1
test "$(grep -Fxc 'OK (skipped=2)' "$round_dir/raw/full.log")" -eq 1
test "$(grep -Ec '^(FAIL|ERROR): ' "$round_dir/raw/full.log")" -eq 0
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  >"$round_dir/raw/security.log" 2>&1
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
for path in sorted(Path("tools/ghb_phase1b").rglob("*.py")):
    compile(path.read_bytes(), str(path), "exec")
print("compile PASS")
PY
```

- [ ] **Step 6: Commit exact25, recompute postcommit and review**

Commit `feat(stage-d): freeze e4 source candidate`, sole parent reviewed C2. Resolve `TASK9_FREEZE_COMMIT/TREE`,
recompute all artifacts from that exact commit tree and require equality with the staged accepted records. Freeze C3 R0
packet and obtain source/freeze Spec/Quality `0/0/0`; old/stale/failed output is never a retry seed.

---

### Task 4 (C4): Build detached Task10 evidence and its review child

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
local clone true and every external counter zero; receipt exact `test_count=871`, `executed_count=869`, `skip_count=2`,
exit 0. The six identity CLI options are required and poisoning any one must reject.

- [ ] **Step 3: Reverify and install only the exact evidence files**

Run `verify_evidence_package(..., replay_receipt=True)` inside the clone with the six explicit identities and require
all three booleans true. Generate custom one-line patches for binding, manifest and receipt; update the handoff/root3
with `apply_patch`. Require exact-seven paths, runtime/tests/Task8.8/Task9/generator/starter/benchmark zero, then commit
`docs(stage-d): record e4 local source evidence`, sole parent `TASK9_FREEZE_COMMIT`.

- [ ] **Step 4: Produce and review the exact-four source review child**

Build canonical `stage_d_e4_clean_source_evidence_review_v1` from the committed evidence blobs. Require verdict PASS,
Critical/High `0/0`, unresolved empty, `eligible_to_request_separate_push_authorization=true`,
`push_authorized=false`, `external_actions_performed=false`; bind evidence and freeze pairs plus all closure/receipt
digests. Install only that JSON and root3 with `apply_patch`, commit
`docs(stage-d): record e4 local source review` with sole parent the evidence commit, and freeze the C4 packet.

A fresh source/evidence review must return `0/0/0`; neither child is pushed here. C4 effects remain all zero.

---

### Task 5 (C5): Publish the reviewed source once and prove the remote bytes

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
the allowed object manifest from `git rev-list --objects START..PUSHED`; for each unique OID record
`oid NUL type NUL size NUL path LF`, sorted bytewise, and bind exact object count, commit count and SHA-256.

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

### Task 6 (C6): Re-run full0 from pushed bytes and hand off to packet construction

**Files:**

- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: detached full0/security/compile/provenance logs and C6 packet

**Interfaces:**

- Consumes: `TASK11_PUSHED_COMMIT/TREE`, evidence-only `TASK11_REVIEW_COMMIT/TREE`.
- Produces: reviewed exact-three handoff commit; no packet install or external effect.

- [ ] **Step 1: Run the exact pushed source from a detached local clone**

Clone locally with `--no-local --no-hardlinks --no-checkout`, remove remote/branch, detach at pushed source. Run full
discovery once with deterministic environment and require exit 0, exactly one `Ran 871`, exactly one
`OK (skipped=2)`, no FAIL/ERROR. Run security modules, Python compile, side-effect counters and Task8.8/9/10/11 raw
provenance recomputation. Require the evidence-only child has sole parent pushed source and exact-one review diff.

- [ ] **Step 2: Commit and review exact-three handoff**

Update root3 only, naming pushed and review pairs separately and keeping Task12 install/host/Authority blocked. Run the
combined docs gate and commit `docs(stage-d): hand off reviewed source to Task12`, sole parent the unpushed Task11 review
child. Require exact-three paths and all executable/evidence/artifact bytes zero. Freeze C6 packet and obtain readiness
review `0/0/0`.

---

### Task 7 (C7): Build and independently review the immutable Task12 packet

**Files:**

- Create only outside checkout: canonical `task12-release-packet.json`, host-fact transcript, packet manifest,
  negative-matrix logs and review report
- Do not install `/etc/ghb-stage-d/e4-fixed-root`, host binding, packet digest pin or fixed-root sidecar

**Interfaces:**

- Consumes: pushed pair, evidence-only Task11 review pair, Task9/10 evidence, and read-only operator-supplied stable
  host facts for one normalized fixed root and Authority socket.
- Produces: reviewed canonical 27-field packet bytes and digest. Effects remain zero.

- [ ] **Step 1: Acquire and freeze exact non-secret host facts read-only**

Require operator input for normalized absolute fixed root, repository UID/GID, Authority socket absolute path,
expected peer UID/GID, reviewed Authority contract digest, host-binding digest and lock-before revision/self-digest.
Read-only probes must prove repository/fixed-root directories are nonsymlink, repository not group/world writable,
fixed-root mode 0700 and stable device/inode/owner/group, and socket is a real nonsymlink Unix socket mode 0660 with
the fixed service owner/group. No secret bytes enter the packet or report. Missing or mutable facts stop C7.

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

- [ ] **Step 3: Run independent packet and mutation review**

Independently reconstruct all 27 leaves, the exact 21-field host record and packet pin relation. Mutation matrix must
reject every missing/unknown/type/NFC/canonical/path/OID/digest/owner/mode/root/socket/peer/Task10/Task11/Task9/source/
runtime inconsistency and every self-consistent replacement. Require install, Authority, socket connection, provider,
model, Canary, Screen, sudo and deletion counters zero. Freeze the C7 packet directory and obtain `0/0/0`; its digest
is the sole C8 input.

---

### Task 8 (C8): Install the reviewed packet and publish Task12 initial release

**Files:**

- Create tracked evidence: `docs/evidence/stage-d-e4-task12-authority-release.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Host writes limited to the reviewed fixed-root sidecar and the two exact immutable pin files

**Interfaces:**

- Consumes: reviewed C7 packet bytes/digest and a fresh exact user authorization naming host, fixed root, pin paths,
  Authority service and the single initial-release command.
- Produces: reviewed same-root dual-ledger/v2 initial release; Canary selected/open with zero calls, Screen dormant/
  unopened/null, then STOP.

- [ ] **Step 1: Revalidate authorization and immutable inputs immediately before write**

Re-read C7 SHA256SUMS; verify deployed checkout equals pushed OID/tree; verify repository/fixed-root/socket/peer facts and
Authority contract; prove no existing sidecar/alternate packet and source worktree clean. Re-run frozen Task12P focused
tests and read-only negative matrix. Any drift stops before install; no source repair is allowed on the frozen tree.

- [ ] **Step 2: Atomically install only the three reviewed pins**

Install the reviewed canonical packet as `<fixed_root>/task12-release-packet.json`, regular single-link owner/group
exact mode 0600. Install the same normalized fixed-root path plus LF at `/etc/ghb-stage-d/e4-fixed-root`, and the exact
packet `self_digest` plus LF at `/etc/ghb-stage-d/completion-authority.task12-packet-digest`, using the separately
reviewed narrow host procedure. Re-read descriptor-bound bytes and metadata; verify the different-UID Authority service
loads the same digest before release. Any sudo or replacement command requires its own immediately preceding review.

- [ ] **Step 3: Execute the sole fixed CLI once**

```bash
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  e4-initial-release \
  --fixed-root "$APPROVED_FIXED_ROOT" \
  --output "$C8_PACKET_DIR/task12-initial-release-result.json"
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

### Task 9 (C9): Execute exactly one Canary and hand off unopened Screen

**Files:**

- Create: `docs/evidence/stage-d-e4-task13-canary-result.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Runtime/tests/source remain byte-identical to pushed source

**Interfaces:**

- Consumes: reviewed C8 state at Canary head C1 and a fresh exact one-Canary authorization.
- Produces: one call/no retry, Canary closed, Screen first established as H0 unopened/null, independent review, STOP.

- [ ] **Step 1: Freeze and review the exact Canary operator packet**

Bind C8 result, current C1 head, Task9 Canary header, schedule, packet/fixed-root/host/Authority, exact authorization
packet/context/time, one sealed permit, one slot, one trial root and command/function chain. Run frozen negative matrix:
foreign/expired/replayed/duck permit, wrong head/phase/schedule/header/host/root, generic first reserve, missing issue
event or effect before current-head checks must reject with effects zero. Focused tests must pass unchanged.

- [ ] **Step 2: Issue at C1 and reserve exactly once C1→C2**

Use fixed pinned Authority issue, verify and live-boundary seal. Call `reserve_e4_first_attempt` once with the reviewed
fixed root for both lock/ledger roots. Require durable issue event, exact envelope/domain/digests, head-free intent,
transition `reserve_first_e4_attempt`, commit-time validity and Authority head C2. Verify all crash prefixes; precommit
replays exact bytes, postcommit accepts only exact issue+commit history proof.

- [ ] **Step 3: Execute exactly one `run_e4_transport_canary_v3` call**

Use the reserved ordinal and reviewed authorization/context/time/root inputs. Require report v3, transport receipt v2,
egress receipt v3, committed ledger binding, conservative/model call count exactly 1, no retry/replacement and no
second permit consumption. Any ambiguous invocation-start state stops and counts conservatively; it is never retried.

- [ ] **Step 4: Close Canary, hand off and stop**

Close/finalize Canary and execute the reviewed two-ledger handoff. Screen becomes H0 for the first time, unopened, null
permit/event/intent/marker, prior generation count 1, Screen cap 40, generation cap 41. Obtain Canary/handoff review
`0/0/0`, commit closed non-secret result/root3 as `docs(stage-d): record e4 canary result`, then STOP.

---

### Task 10 (C10): Persist Screen risk/issuance authorization without opening Screen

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

- [ ] **Step 2: Prove this milestone has no execution capability**

Negative matrix must reject open, issue, verify, seal, issue-event, envelope, intent, journal, marker, reservation,
head/count/ledger mutation and all provider/model/network effects. Re-read Screen H0/unopened/null after the check.

- [ ] **Step 3: Commit reviewed admission and stop**

Persist only the signed short-lived risk/issuance record in the approved evidence root. Obtain review `0/0/0`, create
closed tracked evidence/root3 commit `docs(stage-d): record e4 screen admission`, and STOP. No Screen permit exists;
C11 requires a separate exact Screen40 authorization.

---

### Task 11 (C11): Open Screen, execute at most 40 calls and mandatory stop

**Files:**

- Create: `docs/evidence/stage-d-e4-task15-screen-shadow-result.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- No runtime/test/source modification

**Interfaces:**

- Consumes: reviewed C10 admission, H0 unopened/null state and fresh exact Screen40 authorization.
- Produces: reviewed Screen shadow result with at most 40 Screen and 41 total Generation calls, then mandatory STOP.

- [ ] **Step 1: Freeze the Screen40 operator packet and negative matrix**

Bind Task9 exact schedule/header/source, C10 admission, host/Authority/fixed root, H0 state, 40 ordered slots, trial roots,
replacement policy and exact authorization. Reject permit at H0, pre-open permit after open, combined open+issue,
caller head/clock/verifier, open replay/fork and any downstream effect before H1. Frozen focused suites must pass.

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

- [ ] **Step 5: Review, record and mandatory stop**

Close/finalize Screen, validate every V3 receipt and per-trial root, build exact closed result, and obtain independent
Screen review `0/0/0`. Commit evidence/root3 as `docs(stage-d): record e4 screen shadow result`. Mandatory STOP whether
PASS or failure; do not claim or begin Formal, M1/M2, DEP, probation or production.

---

## Requirement-to-task acceptance map

| design requirement | owning task | authoritative completion evidence |
|---|---|---|
| one operational authority and finite R0/R1/R2 | 0 | exact-four reviewed plan commit and C0 packet |
| raw selector/immutable H1 and exact C1 envelopes | 1 | exact-three RED 4/14, exact9, 38/140/267/42/871 packet and review |
| Task9 direct parent | 2 | exact-four docs commit and review |
| staged real switch/four artifacts/full0 | 3 | exact18 staged, exact25 commit, 871/OK/skip2, review |
| detached clean evidence | 4 | receipt 871/869/2, exact7+exact4, review |
| one non-force publication/remote proof | 5 | exact authorization, remote tip, clone/object manifest, exact-one review child |
| post-push full0/handoff | 6 | detached pushed 871/OK/skip2 and exact-three review |
| immutable Task12 packet | 7 | exact27 canonical packet, independent reconstruction, effects zero, review |
| same-root dual-ledger/v2 release | 8 | reviewed host evidence; Canary 0/open, Screen 0/unopened; STOP |
| one Canary | 9 | C1→C2, one invocation/no retry, H0 handoff, review; STOP |
| risk authorization only | 10 | H0/unopened/null unchanged, admission review; STOP |
| Screen40 | 11 | H0→H1→H2, ≤40/≤41 receipts, review, mandatory STOP |

## Plan self-review checklist

- [x] Sections 1–15 of the convergence design map to the table above with no missing milestone.
- [x] C1 fixed counts/FQNs, C3 exact18/exact25/full0, C4 871/869/2 and all external STOP gates are mechanical.
- [x] C5/C8/C9/C10/C11 require distinct fresh authorizations; local PASS never broadens them.
- [x] Types, function names, record types and 27/21/46-field contracts match the reviewed successor design.
- [x] No unresolved marker, unparsed expectation, class-prefix allowlist or implicit future identity remains.
- [x] Root3/status/report content never becomes packet provenance.
- [x] Every executable edit is test-first; every candidate has exact scope, protected-zero, packet and bounded review.
- [x] C11 always stops and makes no later-phase inference.
