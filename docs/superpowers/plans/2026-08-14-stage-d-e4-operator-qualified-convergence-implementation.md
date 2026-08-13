# Stage-D e4 Operator-Qualified Convergence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Qualify the non-injectable Screen callable and tracked four-operation e4 operator locally, freeze and publish their exact source bytes, perform separately authorized release/Canary/admission/Screen actions, close only after an exact-40 independent review, and then stop.

**Architecture:** A single linear `C0N→CS→CO→C1→C2→C3→C4→C5→C6→C7→C8→C9→C10→C11-preclose→C11-close` chain replaces the rejected C0 plan. CS and CO are fake-only source milestones; C1–C7 progressively bind, qualify, publish, replay, and package the same bytes; C8–C11 use one-use action packages whose manifest is the only inline authority source and whose review/envelope bind its raw bytes. Preclose owns execution but cannot close, while close consumes a frozen selected-slot aggregate and independent review but receives no execution capability.

**Tech Stack:** Python 3 standard library, `unittest`, canonical JSON, SHA-256, Git object plumbing, Bash, existing Stage-D Completion Authority/dual-ledger/V3 adapter interfaces, and repository workflow validators.

**Spec:** `docs/superpowers/specs/2026-08-14-stage-d-e4-operator-qualification-narrowing-design.md`, with parent contracts in `docs/superpowers/specs/2026-08-13-stage-d-e4-live-screen-execution-closure-design.md` and `docs/superpowers/specs/2026-08-13-stage-d-e4-convergence-continuation-design.md`

## Global Constraints

- Plan authoring base is commit `48e804adf050d88c7de763915a0d269bc9e50d44`, tree `3cab3e8662858b153aad80a8c4f43c0e20e4398f`; the committed exact-four plan candidate is derived during C0N and is not guessed in this file.
- The rejected C0 plan and commits `80369f2`, `792f6b5`, and `20bfcc5` remain history-only. Their ignored programs, packets, `.pyc`, counts, logs, hashes, and PASS observations are never implementation inputs, evidence seeds, or authority.
- The only current order is `C0N→CS→CO→C1→C2→C3→C4→C5→C6→C7→C8→C9→C10→C11-preclose→C11-close`; no task consumes an unreviewed predecessor and no gate authorizes its successor implicitly.
- Every milestone has R0 plus at most R1 and R2. R2 failure requires one strictly narrower newly designed milestone or `BLOCKED`; there is no Fix3, renamed R3, supplemental verdict, or unchanged-evidence rerun.
- One implementer owns each task. One independent role reviewer owns that task's R0/R1/R2 disposition. The implementer never writes the reviewer result, and the reviewer has no repository write authority.
- All tracked edits use `apply_patch`. Generated canonical artifacts may be installed only by a generated patch passed to `apply_patch`; rejected/stale tracked artifacts are never copied or used as generation seeds.
- No branch, worktree, dependency, Codex Home overlay, starter-pack change, benchmark change, or business-project change is permitted by this plan.
- Root `task_plan.md`, `findings.md`, and `progress.md` stay below 36,000 bytes; exact traceability remains `17/17/17`; root-state validators and `git diff --check` run at every tracked docs transition.
- CS and CO use temporary roots, an exact private fake Authority/dependency type, and fake adapter results only. Network, push, host/Home write, real Authority/socket, provider/API/model, Canary, Screen, sudo, and deletion effects are exactly zero through C4.
- C5, C8, C9, C10, C11-preclose, and C11-close each require a fresh action-specific expert package. A PASS with Critical/High/Medium `0/0/0` is one-use authorization for only the exact commit/tree, CLI/helper blobs, manifest/review/envelope bytes, argv, cwd, inputs, target, effect classes, and action id named there.
- C11-close additionally requires the frozen preclose aggregate and its independent PASS review while Screen is still open at H2. It cannot generate, execute, reserve, repair, recover, or review those prerequisites.
- Every heavy full run executes once for one executable/oracle byte identity. It repeats only if those bytes, the literal parser, or the bound candidate tree changes.
- Full-suite counts, skip counts, FQN-list digests, future commits/trees/blobs, remote heads, permits, Authority heads, action ids, review ids, result digests, and timestamps are dynamic values. Each is derived in the named predecessor task, frozen in one handoff manifest field, validated literally, and consumed by that field name.
- Public e4 execution remains hard-denied before C3 switches source selectors and before the later external gates pass. Possession of the callable, operator module, package, local PASS, pushed source, or host install never grants a live action.
- Formal, M1, M2, DEP, probation, and production remain blocked after the final close. The final transition is mandatory STOP regardless of outcome.

---

## C0N Authority Gate

This plan is not executable when merely written or committed. Its committed candidate must change exactly this plan plus `task_plan.md`, `findings.md`, and `progress.md`, then receive an independent no-context Spec/Plan/Quality PASS with Critical/High/Medium `0/0/0`. That PASS completes C0N and authorizes only Task 1 CS.

C0N has a fresh `R0 + at most R1/R2` budget. Old C0 remains rejected and exhausted. Any C0N R2 failure narrows to a newly designed smaller milestone or blocks; it never reopens C0 and never authorizes executable edits.

The C0N reviewer receives:

- base commit/tree `48e804adf050d88c7de763915a0d269bc9e50d44` / `3cab3e8662858b153aad80a8c4f43c0e20e4398f`;
- exact committed candidate commit/tree/sole parent and exact-four path/mode/type diff;
- this plan, all three binding designs, and the C0N/CO spec rereview;
- literal static/validator/self-check results and protected-zero evidence;
- a clean tracked/index handoff and zero executable/external effect statement.

The original packet `.agent-state/runs/20260814-stage-d-e4-operator-qualified-convergence-plan-review/role-review/plan-consistency` produced blocking review `0/4/5`; the R1 packet `.agent-state/runs/20260814-stage-d-e4-operator-qualified-convergence-plan-fix1-rereview/role-review/plan-consistency` produced blocking review `0/3/0`. Neither authorizes Task 1. The final C0N R2 packet is `.agent-state/runs/20260814-stage-d-e4-operator-qualified-convergence-plan-fix2-rereview/role-review/plan-consistency`. Only if this exact final amended candidate receives independent Spec/Plan/Quality PASS `0/0/0` does the controller derive `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/c0n-plan-review/R0/handoff.json` with `producer_task=0`, `producer_milestone="C0N"`, actual R2 packet/result/report/evidence bindings, and exact values `C0N_PLAN_COMMIT`, `C0N_PLAN_TREE`, `C0N_PLAN_BLOB_OID`, and `C0N_PLAN_RAW_SHA256`. The authenticated handoff consumer below validates it before Task 1. No R2 reviewer result or C0N handoff is written during Fix2 authoring; any non-PASS R2 result exhausts C0N and requires narrow-or-block, never Fix3.

## File Responsibility Map

`FROZEN_FIELD` names below are dynamic handoff keys. The named task derives the exact value from its committed bytes; later tasks read that key and never guess it.

| file or exact group | owner status | responsibility | first writer | later consumer | frozen identity |
|---|---|---|---|---|---|
| `docs/superpowers/plans/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation.md` | sole operational plan | all 14 task contracts and authority boundaries | C0N | every task | `C0N_PLAN_BLOB_OID`, `C0N_PLAN_RAW_SHA256` |
| `task_plan.md` | root state | current scenario/verification authority | C0N; then each tracked task | validators/reviewer | each task's `ROOT3_DIGEST` |
| `findings.md` | root state | current findings/decisions/blockers | C0N; then each tracked task | validators/reviewer | each task's `ROOT3_DIGEST` |
| `progress.md` | root state | current gate/review/handoff status | C0N; then each tracked task | validators/reviewer | each task's `ROOT3_DIGEST` |
| `tools/ghb_phase1b/adapter.py` | exact-eleven protocol owner | phase-neutral sealed V3 attempt execution | Task 1 | C1/C3/source replay | `CS_ADAPTER_BLOB_OID`, `CS_ADAPTER_RAW_SHA256` |
| `tools/ghb_phase1b/coordinator.py` | exact-eleven selector owner | non-injectable one-attempt Screen candidate and recovery | Task 1; selector-only Task 5 | C9/C11 | `CS_COORDINATOR_BLOB_OID`, then `C3_COORDINATOR_BLOB_OID` |
| `tools/ghb_phase1b/g10_wiring.py` | auxiliary runtime source | fixed source-bound projection/evaluation value functions | Task 1 | C1/C3/C11 | `CS_G10_BLOB_OID`, `CS_G10_RAW_SHA256` |
| `tools/ghb_phase1b/transport_canary.py` | exact-eleven selector owner | phase-neutral V3 helpers; Canary compatibility | Task 1; selector-only Task 5 | C9/C11 | `CS_TRANSPORT_BLOB_OID`, then `C3_TRANSPORT_BLOB_OID` |
| `tools/ghb_phase1b/tests/test_e4_screen_execution.py` | CS oracle | exact ten-method callable/security/effect contract | Task 1 | CO/C1/C3/C4/C6 | `CS_TEST_FQN_LIST_SHA256` |
| `tools/ghb_phase1b/authority_deployment_cli.py` | exact-eleven protocol owner | fixed public operator grammar/exit dispatch | Task 2 | C1/C3/C7–C11 | `CO_CLI_BLOB_OID`, `CO_CLI_RAW_SHA256` |
| `tools/ghb_phase1b/e4_operator.py` | auxiliary runtime source | closed schemas, actual-byte package binding, journals, four operations | Task 2 | C1/C3/C7–C11 | `CO_HELPER_BLOB_OID`, `CO_HELPER_RAW_SHA256` |
| `tools/ghb_phase1b/tests/test_e4_operator.py` | CO oracle | exact operator grammar/schema/effect/recovery contract | Task 2 | C1/C3/C4/C6 | `CO_TEST_FQN_LIST_SHA256` |
| `tools/ghb_phase1b/frozen_inputs.py` | source-freeze implementation | raw 7/4 owner relation plus auxiliary source closure | Task 3 | C3/C4/C6 | `C1_FROZEN_INPUTS_BLOB_OID` |
| `tools/ghb_phase1b/tests/test_frozen_inputs.py`, `tools/ghb_phase1b/tests/test_task9_freeze.py`, `docs/evidence/test_stage_d_e4_clean_source_verifier.py` | source-freeze oracles | independent raw equality/inequality and auxiliary binding | Task 3; Task 5 updates Task9 oracle only | C3/C4/C6 | `C1_SOURCE_ORACLE_SET_DIGEST` |
| `docs/evidence/stage_d_e4_clean_source_verifier.py` | independent verifier | raw Git reconstruction without production helper trust | Task 3 | C3/C4/C6 | `C1_INDEPENDENT_VERIFIER_BLOB_OID` |
| `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json` | tracked C1 baseline | exact-eleven plus auxiliary G10/operator helper closure | Task 3 | C2–C7 | `C1_BASELINE_ARTIFACT_RAW_SHA256` |
| `docs/superpowers/specs/2026-08-14-stage-d-e4-task9-scope-authorization.md` | docs scope owner | direct-parent/exact25 authorization | Task 4 | Task 5 | `C2_SCOPE_BLOB_OID` |
| Task 5 seven production paths: `generation_contract.py`, `auth_route.py`, `authorization.py`, `manifest.py`, `live_boundary.py`, `coordinator.py`, `transport_canary.py` | selector sources | final e3→e4 assignments only | Task 5 | C4–C11 | `C3_RUNTIME_CLOSURE_DIGEST` |
| Task 5 ten test paths under `tools/ghb_phase1b/tests/`: `test_generation_contract.py`, `test_auth_route.py`, `test_authorization_packet.py`, `test_manifest.py`, `test_live_boundary.py`, `test_coordinator.py`, `test_egress_integration.py`, `test_stage_d_security_regressions.py`, `test_transport_canary.py`, `test_task9_freeze.py` | selector/freeze oracles | RED then exact selector/artifact assertions | Task 5 | C4/C6 | `C3_TEST_ORACLE_SET_DIGEST` |
| `docs/superpowers/scripts/stage_d_e4_task9_freeze.py` | artifact generator | build four artifacts from real staged tree | Task 5 | C4/C6 | `C3_GENERATOR_BLOB_OID` |
| four `docs/superpowers/evidence/stage-d-e4-task9-*.json` files | tracked C3 freeze | source/schedule/Canary/Screen identities | Task 5 | C4–C11 | `C3_ARTIFACT_SET_DIGEST` |
| four `docs/evidence/20260811-ghb-stage-d-e4-*` Task10 binding/manifest/receipt/handoff files | tracked C4 evidence | clean branchless no-remote replay and source qualification | Task 6 | C5–C7 | `C4_EVIDENCE_SET_DIGEST` |
| `docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json` | publication evidence child | remote tip/object/clone receipt without changing pushed source | Task 7 | Task 8/9 | `C5_REMOTE_REVIEW_BLOB_OID` |
| `docs/evidence/stage-d-e4-task12-operator-handoff.json` | tracked C7 handoff | source/operator/host/install/null-future-action binding | Task 9 | C8–C11 | `C7_OPERATOR_HANDOFF_RAW_SHA256` |
| `docs/evidence/stage-d-e4-task12-authority-release.json` | tracked C8 evidence | installed files and initial dual-ledger state | Task 10 | C9–C11 | `C8_RELEASE_RAW_SHA256` |
| `docs/evidence/stage-d-e4-task13-canary-result.json` | tracked C9 evidence | one Canary, handoff, mandatory STOP | Task 11 | C10–C11 | `C9_RESULT_RAW_SHA256` |
| `docs/evidence/stage-d-e4-task14-screen-admission.json` | tracked C10 evidence | read-only exact-UTC admission | Task 12 | C11-preclose | `C10_ADMISSION_RAW_SHA256` |
| `docs/evidence/stage-d-e4-task15-screen-preclose.json` | tracked C11-preclose evidence | exact-40 selected-slot aggregate while H2 open | Task 13 | Task 14 | `C11_PRECLOSE_AGGREGATE_RAW_SHA256` |
| `docs/evidence/stage-d-e4-task15-screen-shadow-result.json` | tracked final evidence | one close result and permanent downstream denial | Task 14 | final audit only | `C11_CLOSE_RESULT_RAW_SHA256` |

## Dependency and Authority Chain

```text
C0N reviewed exact-four plan
  -> CS reviewed non-injectable Screen callable
  -> CO reviewed tracked operator/CLI
  -> C1 reviewed raw source baseline
  -> C2 reviewed direct-parent authorization
  -> C3 reviewed selector switch and four artifacts
  -> C4 reviewed clean local source evidence
  -> C5 separately authorized one push
  -> C6 reviewed detached pushed-source replay
  -> C7 reviewed immutable deployment/operator handoff
  -> C8 separately authorized install and initial release
  -> C9 separately authorized one Canary and STOP
  -> C10 separately authorized read-only admission and STOP
  -> C11-preclose separately authorized Screen execution and STOP
  -> independent exact-40 aggregate review
  -> C11-close separately authorized close-only command and final STOP
```

No arrow can be bypassed. A handoff records facts; it is not the authorization named by the next arrow.

## Review State Machine and Packet Contract

Each task follows this state machine:

```text
PREFLIGHT -> RED_OR_NEGATIVE_PREFLIGHT -> CANDIDATE -> GATES -> COMMIT
          -> PACKET_FROZEN -> R0 -> PASS
                                -> FAIL -> FIX1 -> R1 -> PASS
                                                   -> FAIL -> FIX2 -> R2 -> PASS
                                                                      -> FAIL -> NARROW_OR_BLOCK
```

The initial packet and handoff paths are closed here; Fix1 changes only `-r0/` to `-r1/` in the packet path and Fix2 changes it to `-r2/`:

| task | initial review packet | reviewed handoff |
|---|---|---|
| 1 | `.agent-state/runs/20260814-stage-d-e4-task01-cs-r0/role-review/qa` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-01-cs/R0/handoff.json` |
| 2 | `.agent-state/runs/20260814-stage-d-e4-task02-co-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-02-co/R0/handoff.json` |
| 3 | `.agent-state/runs/20260814-stage-d-e4-task03-c1-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-03-c1/R0/handoff.json` |
| 4 | `.agent-state/runs/20260814-stage-d-e4-task04-c2-r0/role-review/plan-consistency` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-04-c2/R0/handoff.json` |
| 5 | `.agent-state/runs/20260814-stage-d-e4-task05-c3-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-05-c3/R0/handoff.json` |
| 6 | `.agent-state/runs/20260814-stage-d-e4-task06-c4-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-06-c4/R0/handoff.json` |
| 7 | `.agent-state/runs/20260814-stage-d-e4-task07-c5-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-07-c5/R0/handoff.json` |
| 8 | `.agent-state/runs/20260814-stage-d-e4-task08-c6-r0/role-review/source-readiness` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-08-c6/R0/handoff.json` |
| 9 | `.agent-state/runs/20260814-stage-d-e4-task09-c7-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-09-c7/R0/handoff.json` |
| 10 | `.agent-state/runs/20260814-stage-d-e4-task10-c8-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-10-c8/R0/handoff.json` |
| 11 | `.agent-state/runs/20260814-stage-d-e4-task11-c9-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-11-c9/R0/handoff.json` |
| 12 | `.agent-state/runs/20260814-stage-d-e4-task12-c10-r0/role-review/security` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-12-c10/R0/handoff.json` |
| 13 | `.agent-state/runs/20260814-stage-d-e4-task13-c11-preclose-r0/role-review/execution-evidence` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-13-c11-preclose/R0/handoff.json` |
| 14 | `.agent-state/runs/20260814-stage-d-e4-task14-c11-close-r0/role-review/final-audit` | `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-14-c11-close/R0/handoff.json` |

Every packet contains nonempty `review-packet.md`, `diff.patch`, `changed-files.txt`, `evidence-ledger.md`, `waivers.md`, and `dirty-worktree-summary.json`, plus the task's immutable raw evidence directory. After review, `role-review-result.json` has the exact fields `role`, `verdict`, `dimension_verdicts`, `critical_findings`, `high_findings`, `medium_findings`, and `findings`; every dimension row has exactly `dimension` and `verdict`. The validator used by every handoff consumer is always the result-requiring form:

```bash
python3 starter-pack/project/.agents/scripts/validate-role-review-packet.py \
  --root . --packet "$ROLE_PACKET" --risk-tier high --require-result --format json
```

The reviewer receives exact base/head, base/head trees, sole parent, commit subject, changed path/mode/type set, RED and identical GREEN or negative preflight, parser source digest, effect counters, packet SHA-256 set, and clean tracked/index status. Reviewer output is `role-review-result.json` under the packet only. PASS requires Spec/Quality or Spec/Plan/Quality as named by the task and Critical/High/Medium `0/0/0`.

## Authenticated Dynamic Handoff Contract

Every task freezes exactly the reviewed handoff path in the table after candidate commit and review PASS. The canonical location remains the table's `R0/handoff.json` after an R1 or R2 PASS; `review_packet_path` names the actual passing round. The handoff is compact canonical JSON without a trailing LF. It is an authenticated index over actual Git objects, the standard packet/result, the implementer report, named evidence, and typed exported values—not a self-asserted PASS record.

```python
HANDOFF_FIELDS = (
    "record_type", "schema_version", "producer_task", "producer_milestone",
    "base_commit", "base_tree", "candidate_commit", "candidate_tree",
    "candidate_parent", "commit_subject", "changed_paths",
    "diff_numstat_raw_sha256", "review_packet_path",
    "review_packet_raw_sha256", "review_result_path",
    "review_result_raw_sha256", "review_role", "review_machine_verdict",
    "required_dimension_verdicts", "critical_findings", "high_findings",
    "medium_findings", "implementer_report_path",
    "implementer_report_raw_sha256", "evidence_artifacts",
    "allowed_effect_evidence", "values", "self_digest",
)
REVIEW_DIMENSION_FIELDS = ("dimension", "verdict")
HANDOFF_EVIDENCE_FIELDS = ("name", "path", "raw_sha256")
HANDOFF_EFFECT_EVIDENCE_FIELDS = (
    "effect_class", "path", "raw_sha256", "observed_count",
)
ROLE_REVIEW_RESULT_FIELDS = (
    "role", "verdict", "dimension_verdicts", "critical_findings",
    "high_findings", "medium_findings", "findings",
)
```

`record_type="stage_d_e4_operator_convergence_handoff_v2"` and `schema_version=2`. `changed_paths` is the sorted unique exact committed path list. `diff_numstat_raw_sha256` hashes the literal bytes from `git diff --numstat BASE CANDIDATE --`. The packet/result/report/evidence paths are repository-relative nonsymlink regular files; the review result path is exactly `review_packet_path/role-review-result.json`. `self_digest` hashes canonical handoff bytes after replacing only `self_digest` with the empty string. External predecessors C5, C8, C9, C10, C11-preclose, and C11-close additionally carry actual `action-review` and `allowed-effects` evidence bytes; no later task infers those bytes from handoff prose.

The exact ordered exported-value and required-review contracts are:

```python
HANDOFF_CONTRACTS = {
    "C0N": (0, "plan-consistency", ("Spec", "Plan", "Quality"), (
        "C0N_PLAN_COMMIT", "C0N_PLAN_TREE", "C0N_PLAN_BLOB_OID",
        "C0N_PLAN_RAW_SHA256",
    )),
    "CS": (1, "qa", ("Spec", "Quality"), (
        "CS_REVIEWED_COMMIT", "CS_REVIEWED_TREE", "CS_ADAPTER_BLOB_OID",
        "CS_ADAPTER_RAW_SHA256", "CS_COORDINATOR_BLOB_OID",
        "CS_COORDINATOR_RAW_SHA256", "CS_G10_BLOB_OID", "CS_G10_RAW_SHA256",
        "CS_TRANSPORT_BLOB_OID", "CS_TRANSPORT_RAW_SHA256",
        "CS_TEST_FQN_LIST_SHA256", "CS_FULL_FQN_COUNT",
        "CS_FULL_FQN_LIST_SHA256", "CS_FULL_SKIP_FQN_LIST_SHA256", "ROOT3_DIGEST",
    )),
    "CO": (2, "security", ("Spec", "Quality", "Security"), (
        "CO_REVIEWED_COMMIT", "CO_REVIEWED_TREE", "CO_CLI_BLOB_OID",
        "CO_CLI_RAW_SHA256", "CO_HELPER_BLOB_OID", "CO_HELPER_RAW_SHA256",
        "CO_TEST_FQN_LIST_SHA256", "CO_FULL_FQN_COUNT",
        "CO_FULL_FQN_LIST_SHA256", "CO_FULL_SKIP_FQN_LIST_SHA256",
        "CO_FULL_SKIP_COUNT", "CO_STALE_FAIL_FQN_LIST_SHA256",
        "CO_STALE_ERROR_FQN_LIST_SHA256", "CO_SELECTED_SLOT_FIELDS_SHA256",
        "ROOT3_DIGEST",
    )),
    "C1": (3, "security", ("Spec", "Quality", "Security"), (
        "C1_REVIEWED_COMMIT", "C1_REVIEWED_TREE", "C1_FROZEN_INPUTS_BLOB_OID",
        "C1_BASELINE_ARTIFACT_RAW_SHA256", "C1_PROTOCOL_OWNER_SET_DIGEST",
        "C1_AUXILIARY_SOURCE_SET_DIGEST", "C1_SOURCE_ORACLE_SET_DIGEST",
        "C1_INDEPENDENT_VERIFIER_BLOB_OID", "C1_FULL_FQN_COUNT",
        "C1_FULL_FQN_LIST_SHA256", "C1_FULL_SKIP_COUNT",
        "C1_FULL_SKIP_FQN_LIST_SHA256", "C1_STALE_FAIL_FQN_LIST_SHA256",
        "C1_STALE_ERROR_FQN_LIST_SHA256", "ROOT3_DIGEST",
    )),
    "C2": (4, "plan-consistency", ("Spec", "Plan", "Quality"), (
        "C2_REVIEWED_COMMIT", "C2_REVIEWED_TREE", "C2_SCOPE_BLOB_OID",
        "C2_SCOPE_RAW_SHA256", "C2_EXACT25_PATH_LIST_SHA256",
        "C2_STAGED18_PATH_LIST_SHA256", "C2_ASSIGNMENT_FQN_LIST_SHA256",
        "ROOT3_DIGEST",
    )),
    "C3": (5, "security", ("Spec", "Quality", "Security"), (
        "C3_REVIEWED_COMMIT", "C3_REVIEWED_TREE", "C3_STAGED18_TREE",
        "C3_STAGED18_PATH_LIST_SHA256", "C3_EXACT25_PATH_LIST_SHA256",
        "C3_RUNTIME_CLOSURE_DIGEST", "C3_TEST_ORACLE_SET_DIGEST",
        "C3_GENERATOR_BLOB_OID", "C3_ARTIFACT_SET_DIGEST", "C3_CLI_BLOB_OID",
        "C3_CLI_RAW_SHA256", "C3_HELPER_BLOB_OID", "C3_HELPER_RAW_SHA256",
        "C3_FULL_FQN_COUNT", "C3_FULL_FQN_LIST_SHA256", "C3_FULL_SKIP_COUNT",
        "C3_FULL_SKIP_FQN_LIST_SHA256", "C3_REVIEW_PACKET_PATH",
        "C3_FULL_FQN_PACKET_RELATIVE_PATH",
        "C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH", "C3_FQN_LIST_FORMAT_VERSION",
        "ROOT3_DIGEST",
    )),
    "C4": (6, "security", ("Source", "Spec", "Quality", "Security"), (
        "C4_REVIEWED_COMMIT", "C4_REVIEWED_TREE", "C4_BINDING_RAW_SHA256",
        "C4_MANIFEST_RAW_SHA256", "C4_RECEIPT_RAW_SHA256",
        "C4_HANDOFF_RAW_SHA256", "C4_EVIDENCE_SET_DIGEST", "C4_CLONE_TREE",
        "C4_REPLAY_FQN_COUNT", "C4_REPLAY_FQN_LIST_SHA256",
        "C4_REPLAY_SKIP_COUNT", "C4_REPLAY_SKIP_FQN_LIST_SHA256",
        "C4_REVIEW_PACKET_PATH", "C4_SOURCE_FQN_PACKET_RELATIVE_PATH",
        "C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH", "C4_FQN_LIST_FORMAT_VERSION",
        "ROOT3_DIGEST",
    )),
    "C5": (7, "security", ("Remote", "Source", "Quality", "Security"), (
        "C5_PUSHED_COMMIT", "C5_PUSHED_TREE", "C5_REVIEW_COMMIT",
        "C5_REVIEW_TREE", "C5_REMOTE_REVIEW_BLOB_OID",
        "C5_REMOTE_REVIEW_RAW_SHA256", "C5_OBJECT_MANIFEST_RAW_SHA256",
        "C5_REMOTE_AFTER_OID", "ROOT3_DIGEST",
    )),
    "C6": (8, "source-readiness", ("Source", "Provenance", "Quality"), (
        "C6_REVIEWED_COMMIT", "C6_REVIEWED_TREE", "C6_REPLAY_FQN_COUNT",
        "C6_REPLAY_FQN_LIST_SHA256", "C6_REPLAY_SKIP_COUNT",
        "C6_REPLAY_SKIP_FQN_LIST_SHA256", "C6_PROVENANCE_DIGEST", "ROOT3_DIGEST",
    )),
    "C7": (9, "security", ("Host", "Packet", "Source", "Operator", "Security"), (
        "C7_REVIEWED_COMMIT", "C7_REVIEWED_TREE", "C7_OPERATOR_HANDOFF_BLOB_OID",
        "C7_OPERATOR_HANDOFF_RAW_SHA256", "C7_TASK12_PACKET_PATH",
        "C7_TASK12_PACKET_RAW_SHA256", "C7_TASK12_PACKET_SELF_DIGEST",
        "C7_HOST_BINDING_PATH", "C7_HOST_BINDING_RAW_SHA256",
        "C7_HOST_BINDING_SELF_DIGEST", "C7_CLI_BLOB_OID", "C7_CLI_RAW_SHA256",
        "C7_HELPER_BLOB_OID", "C7_HELPER_RAW_SHA256", "C7_FIXED_ROOT",
        "C7_REPOSITORY_UID", "C7_REPOSITORY_GID", "C7_AUTHORITY_SOCKET_PATH",
        "C7_HOST_FACTS_DIGEST", "C7_SHA256SUMS_RAW_SHA256", "C7_SUDO_PATH",
        "C7_SUDO_RAW_SHA256", "C7_SUDO_OWNER_UID", "C7_SUDO_OWNER_GID",
        "C7_SUDO_MODE", "C7_PYTHON_PATH", "C7_PYTHON_RAW_SHA256",
        "C7_PYTHON_OWNER_UID", "C7_PYTHON_OWNER_GID", "C7_PYTHON_MODE",
        "ROOT3_DIGEST",
    )),
    "C8": (10, "security", ("Host", "Authority", "Recovery", "Security"), (
        "C8_REVIEWED_COMMIT", "C8_REVIEWED_TREE", "C8_RELEASE_BLOB_OID",
        "C8_RELEASE_RAW_SHA256", "C8_ACTIVE_STATE_SELF_DIGEST",
        "C8_AUTHORITY_HEAD", "C8_CANARY_LEDGER_HEAD",
        "C8_CANARY_LEDGER_SELF_DIGEST", "C8_SCREEN_LEDGER_HEAD",
        "C8_SCREEN_LEDGER_SELF_DIGEST", "C8_INSTALLED_FILE_SET_DIGEST",
        "ROOT3_DIGEST",
    )),
    "C9": (11, "security", ("Authority", "Canary", "Recovery", "Security"), (
        "C9_REVIEWED_COMMIT", "C9_REVIEWED_TREE", "C9_RESULT_BLOB_OID",
        "C9_RESULT_RAW_SHA256", "C9_ACTION_ID", "C9_TERMINAL_RAW_SHA256",
        "C9_JOURNAL_HEAD_RAW_SHA256", "C9_AUTHORITY_HEAD",
        "C9_CANARY_LEDGER_HEAD", "C9_SCREEN_LEDGER_HEAD",
        "C9_CANARY_RECEIPT_RAW_SHA256", "ROOT3_DIGEST",
    )),
    "C10": (12, "security", ("Authority", "Risk", "Read-Only", "Security"), (
        "C10_REVIEWED_COMMIT", "C10_REVIEWED_TREE", "C10_ADMISSION_BLOB_OID",
        "C10_ADMISSION_RAW_SHA256", "C10_ACTION_ID", "C10_TERMINAL_RAW_SHA256",
        "C10_JOURNAL_HEAD_RAW_SHA256", "C10_VERIFICATION_TIME_UTC",
        "C10_AUTHORITY_STATE_RAW_SHA256", "C10_CANARY_LEDGER_RAW_SHA256",
        "C10_SCREEN_LEDGER_RAW_SHA256", "ROOT3_DIGEST",
    )),
    "C11-preclose": (13, "execution-evidence", (
        "Authority", "Screen", "Aggregate", "Recovery", "Security",
    ), (
        "C11_PRECLOSE_REVIEWED_COMMIT", "C11_PRECLOSE_REVIEWED_TREE",
        "C11_PRECLOSE_AGGREGATE_BLOB_OID", "C11_PRECLOSE_AGGREGATE_RAW_SHA256",
        "C11_PRECLOSE_ACTION_ID", "C11_PRECLOSE_TERMINAL_RAW_SHA256",
        "C11_PRECLOSE_JOURNAL_HEAD_RAW_SHA256", "C11_OPEN_H2_AUTHORITY_HEAD",
        "C11_OPEN_H2_SCREEN_LEDGER_HEAD", "C11_SELECTED_SLOT_COUNT",
        "C11_ATTEMPT_RECORD_COUNT", "C11_SCREEN_CALL_COUNT",
        "C11_GENERATION_CALL_COUNT", "ROOT3_DIGEST",
    )),
    "C11-close": (14, "final-audit", (
        "Authority", "Aggregate", "Close", "Recovery", "Security",
    ), (
        "C11_CLOSE_REVIEWED_COMMIT", "C11_CLOSE_REVIEWED_TREE",
        "C11_CLOSE_RESULT_BLOB_OID", "C11_CLOSE_RESULT_RAW_SHA256",
        "C11_AGGREGATE_REVIEW_RAW_SHA256", "C11_CLOSE_ACTION_ID",
        "C11_CLOSE_TERMINAL_RAW_SHA256", "C11_FINAL_AUTHORITY_HEAD",
        "C11_FINAL_SCREEN_LEDGER_HEAD", "C11_CLOSE_CALL_COUNT", "ROOT3_DIGEST",
    )),
}
```

The following literal helper is installed with `apply_patch` at `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/contracts/reviewed-handoff-consumer-v2.py` before each task consumes a handoff. Its fenced bytes, including the final LF, have SHA-256 `sha256:88f96678c65f1ef3392c7f75ee5bca91ede024cea4beecb2eb041efd89a00511`; a different helper byte is a hard stop. It validates before emitting only the ordered values as NUL-delimited UTF-8.

```python
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

HANDOFF_FIELDS = (
    "record_type", "schema_version", "producer_task", "producer_milestone",
    "base_commit", "base_tree", "candidate_commit", "candidate_tree",
    "candidate_parent", "commit_subject", "changed_paths",
    "diff_numstat_raw_sha256", "review_packet_path",
    "review_packet_raw_sha256", "review_result_path",
    "review_result_raw_sha256", "review_role", "review_machine_verdict",
    "required_dimension_verdicts", "critical_findings", "high_findings",
    "medium_findings", "implementer_report_path",
    "implementer_report_raw_sha256", "evidence_artifacts",
    "allowed_effect_evidence", "values", "self_digest",
)
REVIEW_DIMENSION_FIELDS = ("dimension", "verdict")
HANDOFF_EVIDENCE_FIELDS = ("name", "path", "raw_sha256")
HANDOFF_EFFECT_EVIDENCE_FIELDS = (
    "effect_class", "path", "raw_sha256", "observed_count",
)
ROLE_REVIEW_RESULT_FIELDS = (
    "role", "verdict", "dimension_verdicts", "critical_findings",
    "high_findings", "medium_findings", "findings",
)
HANDOFF_CONTRACTS = {
    "C0N": (0, "plan-consistency", ("Spec", "Plan", "Quality"), (
        "C0N_PLAN_COMMIT", "C0N_PLAN_TREE", "C0N_PLAN_BLOB_OID", "C0N_PLAN_RAW_SHA256",
    )),
    "CS": (1, "qa", ("Spec", "Quality"), (
        "CS_REVIEWED_COMMIT", "CS_REVIEWED_TREE", "CS_ADAPTER_BLOB_OID", "CS_ADAPTER_RAW_SHA256",
        "CS_COORDINATOR_BLOB_OID", "CS_COORDINATOR_RAW_SHA256", "CS_G10_BLOB_OID", "CS_G10_RAW_SHA256",
        "CS_TRANSPORT_BLOB_OID", "CS_TRANSPORT_RAW_SHA256", "CS_TEST_FQN_LIST_SHA256", "CS_FULL_FQN_COUNT",
        "CS_FULL_FQN_LIST_SHA256", "CS_FULL_SKIP_FQN_LIST_SHA256", "ROOT3_DIGEST",
    )),
    "CO": (2, "security", ("Spec", "Quality", "Security"), (
        "CO_REVIEWED_COMMIT", "CO_REVIEWED_TREE", "CO_CLI_BLOB_OID", "CO_CLI_RAW_SHA256",
        "CO_HELPER_BLOB_OID", "CO_HELPER_RAW_SHA256", "CO_TEST_FQN_LIST_SHA256", "CO_FULL_FQN_COUNT",
        "CO_FULL_FQN_LIST_SHA256", "CO_FULL_SKIP_FQN_LIST_SHA256", "CO_FULL_SKIP_COUNT",
        "CO_STALE_FAIL_FQN_LIST_SHA256", "CO_STALE_ERROR_FQN_LIST_SHA256",
        "CO_SELECTED_SLOT_FIELDS_SHA256", "ROOT3_DIGEST",
    )),
    "C1": (3, "security", ("Spec", "Quality", "Security"), (
        "C1_REVIEWED_COMMIT", "C1_REVIEWED_TREE", "C1_FROZEN_INPUTS_BLOB_OID", "C1_BASELINE_ARTIFACT_RAW_SHA256",
        "C1_PROTOCOL_OWNER_SET_DIGEST", "C1_AUXILIARY_SOURCE_SET_DIGEST", "C1_SOURCE_ORACLE_SET_DIGEST",
        "C1_INDEPENDENT_VERIFIER_BLOB_OID", "C1_FULL_FQN_COUNT", "C1_FULL_FQN_LIST_SHA256",
        "C1_FULL_SKIP_COUNT", "C1_FULL_SKIP_FQN_LIST_SHA256", "C1_STALE_FAIL_FQN_LIST_SHA256",
        "C1_STALE_ERROR_FQN_LIST_SHA256", "ROOT3_DIGEST",
    )),
    "C2": (4, "plan-consistency", ("Spec", "Plan", "Quality"), (
        "C2_REVIEWED_COMMIT", "C2_REVIEWED_TREE", "C2_SCOPE_BLOB_OID", "C2_SCOPE_RAW_SHA256",
        "C2_EXACT25_PATH_LIST_SHA256", "C2_STAGED18_PATH_LIST_SHA256", "C2_ASSIGNMENT_FQN_LIST_SHA256", "ROOT3_DIGEST",
    )),
    "C3": (5, "security", ("Spec", "Quality", "Security"), (
        "C3_REVIEWED_COMMIT", "C3_REVIEWED_TREE", "C3_STAGED18_TREE", "C3_STAGED18_PATH_LIST_SHA256",
        "C3_EXACT25_PATH_LIST_SHA256", "C3_RUNTIME_CLOSURE_DIGEST", "C3_TEST_ORACLE_SET_DIGEST",
        "C3_GENERATOR_BLOB_OID", "C3_ARTIFACT_SET_DIGEST", "C3_CLI_BLOB_OID", "C3_CLI_RAW_SHA256",
        "C3_HELPER_BLOB_OID", "C3_HELPER_RAW_SHA256", "C3_FULL_FQN_COUNT", "C3_FULL_FQN_LIST_SHA256",
        "C3_FULL_SKIP_COUNT", "C3_FULL_SKIP_FQN_LIST_SHA256", "C3_REVIEW_PACKET_PATH", "C3_FULL_FQN_PACKET_RELATIVE_PATH",
        "C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH", "C3_FQN_LIST_FORMAT_VERSION", "ROOT3_DIGEST",
    )),
    "C4": (6, "security", ("Source", "Spec", "Quality", "Security"), (
        "C4_REVIEWED_COMMIT", "C4_REVIEWED_TREE", "C4_BINDING_RAW_SHA256", "C4_MANIFEST_RAW_SHA256",
        "C4_RECEIPT_RAW_SHA256", "C4_HANDOFF_RAW_SHA256", "C4_EVIDENCE_SET_DIGEST", "C4_CLONE_TREE",
        "C4_REPLAY_FQN_COUNT", "C4_REPLAY_FQN_LIST_SHA256", "C4_REPLAY_SKIP_COUNT",
        "C4_REPLAY_SKIP_FQN_LIST_SHA256", "C4_REVIEW_PACKET_PATH", "C4_SOURCE_FQN_PACKET_RELATIVE_PATH",
        "C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH", "C4_FQN_LIST_FORMAT_VERSION", "ROOT3_DIGEST",
    )),
    "C5": (7, "security", ("Remote", "Source", "Quality", "Security"), (
        "C5_PUSHED_COMMIT", "C5_PUSHED_TREE", "C5_REVIEW_COMMIT", "C5_REVIEW_TREE",
        "C5_REMOTE_REVIEW_BLOB_OID", "C5_REMOTE_REVIEW_RAW_SHA256", "C5_OBJECT_MANIFEST_RAW_SHA256",
        "C5_REMOTE_AFTER_OID", "ROOT3_DIGEST",
    )),
    "C6": (8, "source-readiness", ("Source", "Provenance", "Quality"), (
        "C6_REVIEWED_COMMIT", "C6_REVIEWED_TREE", "C6_REPLAY_FQN_COUNT", "C6_REPLAY_FQN_LIST_SHA256",
        "C6_REPLAY_SKIP_COUNT", "C6_REPLAY_SKIP_FQN_LIST_SHA256", "C6_PROVENANCE_DIGEST", "ROOT3_DIGEST",
    )),
    "C7": (9, "security", ("Host", "Packet", "Source", "Operator", "Security"), (
        "C7_REVIEWED_COMMIT", "C7_REVIEWED_TREE", "C7_OPERATOR_HANDOFF_BLOB_OID", "C7_OPERATOR_HANDOFF_RAW_SHA256",
        "C7_TASK12_PACKET_PATH", "C7_TASK12_PACKET_RAW_SHA256", "C7_TASK12_PACKET_SELF_DIGEST",
        "C7_HOST_BINDING_PATH", "C7_HOST_BINDING_RAW_SHA256", "C7_HOST_BINDING_SELF_DIGEST", "C7_CLI_BLOB_OID",
        "C7_CLI_RAW_SHA256", "C7_HELPER_BLOB_OID", "C7_HELPER_RAW_SHA256", "C7_FIXED_ROOT",
        "C7_REPOSITORY_UID", "C7_REPOSITORY_GID", "C7_AUTHORITY_SOCKET_PATH", "C7_HOST_FACTS_DIGEST",
        "C7_SHA256SUMS_RAW_SHA256", "C7_SUDO_PATH", "C7_SUDO_RAW_SHA256", "C7_SUDO_OWNER_UID",
        "C7_SUDO_OWNER_GID", "C7_SUDO_MODE", "C7_PYTHON_PATH", "C7_PYTHON_RAW_SHA256",
        "C7_PYTHON_OWNER_UID", "C7_PYTHON_OWNER_GID", "C7_PYTHON_MODE", "ROOT3_DIGEST",
    )),
    "C8": (10, "security", ("Host", "Authority", "Recovery", "Security"), (
        "C8_REVIEWED_COMMIT", "C8_REVIEWED_TREE", "C8_RELEASE_BLOB_OID", "C8_RELEASE_RAW_SHA256",
        "C8_ACTIVE_STATE_SELF_DIGEST", "C8_AUTHORITY_HEAD", "C8_CANARY_LEDGER_HEAD",
        "C8_CANARY_LEDGER_SELF_DIGEST", "C8_SCREEN_LEDGER_HEAD", "C8_SCREEN_LEDGER_SELF_DIGEST",
        "C8_INSTALLED_FILE_SET_DIGEST", "ROOT3_DIGEST",
    )),
    "C9": (11, "security", ("Authority", "Canary", "Recovery", "Security"), (
        "C9_REVIEWED_COMMIT", "C9_REVIEWED_TREE", "C9_RESULT_BLOB_OID", "C9_RESULT_RAW_SHA256", "C9_ACTION_ID",
        "C9_TERMINAL_RAW_SHA256", "C9_JOURNAL_HEAD_RAW_SHA256", "C9_AUTHORITY_HEAD",
        "C9_CANARY_LEDGER_HEAD", "C9_SCREEN_LEDGER_HEAD", "C9_CANARY_RECEIPT_RAW_SHA256", "ROOT3_DIGEST",
    )),
    "C10": (12, "security", ("Authority", "Risk", "Read-Only", "Security"), (
        "C10_REVIEWED_COMMIT", "C10_REVIEWED_TREE", "C10_ADMISSION_BLOB_OID", "C10_ADMISSION_RAW_SHA256",
        "C10_ACTION_ID", "C10_TERMINAL_RAW_SHA256", "C10_JOURNAL_HEAD_RAW_SHA256", "C10_VERIFICATION_TIME_UTC",
        "C10_AUTHORITY_STATE_RAW_SHA256", "C10_CANARY_LEDGER_RAW_SHA256", "C10_SCREEN_LEDGER_RAW_SHA256", "ROOT3_DIGEST",
    )),
    "C11-preclose": (13, "execution-evidence", ("Authority", "Screen", "Aggregate", "Recovery", "Security"), (
        "C11_PRECLOSE_REVIEWED_COMMIT", "C11_PRECLOSE_REVIEWED_TREE", "C11_PRECLOSE_AGGREGATE_BLOB_OID",
        "C11_PRECLOSE_AGGREGATE_RAW_SHA256", "C11_PRECLOSE_ACTION_ID", "C11_PRECLOSE_TERMINAL_RAW_SHA256",
        "C11_PRECLOSE_JOURNAL_HEAD_RAW_SHA256", "C11_OPEN_H2_AUTHORITY_HEAD", "C11_OPEN_H2_SCREEN_LEDGER_HEAD",
        "C11_SELECTED_SLOT_COUNT", "C11_ATTEMPT_RECORD_COUNT", "C11_SCREEN_CALL_COUNT",
        "C11_GENERATION_CALL_COUNT", "ROOT3_DIGEST",
    )),
    "C11-close": (14, "final-audit", ("Authority", "Aggregate", "Close", "Recovery", "Security"), (
        "C11_CLOSE_REVIEWED_COMMIT", "C11_CLOSE_REVIEWED_TREE", "C11_CLOSE_RESULT_BLOB_OID",
        "C11_CLOSE_RESULT_RAW_SHA256", "C11_AGGREGATE_REVIEW_RAW_SHA256", "C11_CLOSE_ACTION_ID",
        "C11_CLOSE_TERMINAL_RAW_SHA256", "C11_FINAL_AUTHORITY_HEAD", "C11_FINAL_SCREEN_LEDGER_HEAD",
        "C11_CLOSE_CALL_COUNT", "ROOT3_DIGEST",
    )),
}
EXTERNAL_EVIDENCE = {
    "C5": ("action-review", "allowed-effects"),
    "C8": ("action-review", "allowed-effects"),
    "C9": ("action-review", "allowed-effects"),
    "C10": ("action-review", "allowed-effects"),
    "C11-preclose": ("action-review", "allowed-effects"),
    "C11-close": ("aggregate-review", "action-review", "allowed-effects"),
}
ABSOLUTE_PATH_FIELDS = {
    "C7_TASK12_PACKET_PATH", "C7_HOST_BINDING_PATH", "C7_FIXED_ROOT",
    "C7_AUTHORITY_SOCKET_PATH", "C7_SUDO_PATH", "C7_PYTHON_PATH",
}
RELATIVE_PATH_FIELDS = {
    "C3_REVIEW_PACKET_PATH", "C4_REVIEW_PACKET_PATH",
    "C3_FULL_FQN_PACKET_RELATIVE_PATH", "C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH",
    "C4_SOURCE_FQN_PACKET_RELATIVE_PATH", "C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH",
}
FORMAT_FIELDS = {"C3_FQN_LIST_FORMAT_VERSION", "C4_FQN_LIST_FORMAT_VERSION"}
UTC_FIELDS = {"C10_VERIFICATION_TIME_UTC"}
MODE_FIELDS = {"C7_SUDO_MODE", "C7_PYTHON_MODE"}
ID_FIELDS = {"C9_ACTION_ID", "C10_ACTION_ID", "C11_PRECLOSE_ACTION_ID", "C11_CLOSE_ACTION_ID"}

def reject_duplicates(pairs):
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sha256(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()

def safe_text(value):
    assert type(value) is str and value
    assert re.search(r"[\x00-\x1f\x7f]", value) is None
    return value

def repo_path(repo, value, *, directory=False):
    safe_text(value)
    pure = PurePosixPath(value)
    assert not pure.is_absolute() and pure.parts and "." not in pure.parts and ".." not in pure.parts
    path = repo.joinpath(*pure.parts)
    assert path.resolve(strict=True).is_relative_to(repo)
    current = repo
    for part in pure.parts:
        current = current / part
        assert not stat.S_ISLNK(os.lstat(current).st_mode)
    assert path.is_dir() if directory else path.is_file() and stat.S_ISREG(os.stat(path).st_mode)
    return path

def parse_json(raw, *, canonical_required):
    value = json.loads(raw, object_pairs_hook=reject_duplicates)
    assert type(value) is dict
    if canonical_required:
        assert raw == canonical(value)
    return value

def validate_export(name, value):
    if name in ABSOLUTE_PATH_FIELDS:
        safe_text(value)
        assert Path(value).is_absolute() and os.path.normpath(value) == value
        if name == "C7_SUDO_PATH":
            assert value == "/usr/bin/sudo"
        if name == "C7_PYTHON_PATH":
            assert value == "/usr/bin/python3"
        return
    if name in RELATIVE_PATH_FIELDS:
        safe_text(value)
        pure = PurePosixPath(value)
        assert not pure.is_absolute() and pure.parts and "." not in pure.parts and ".." not in pure.parts
        return
    if name in FORMAT_FIELDS:
        assert type(value) is str and value == "sorted-unique-unittest-fqn-v1"
        return
    if name in UTC_FIELDS:
        safe_text(value)
        assert re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value)
        assert datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == value
        return
    if name in ID_FIELDS:
        safe_text(value)
        assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}", value)
        return
    if name in MODE_FIELDS:
        assert type(value) is int and 0 <= value <= 0o7777
        return
    if name.endswith(("_UID", "_GID", "_COUNT")):
        assert type(value) is int and 0 <= value <= 1_000_000
        return
    if name.endswith(("_COMMIT", "_TREE", "_BLOB_OID", "_OID")):
        assert type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value)
        return
    if name.endswith(("_RAW_SHA256", "_SHA256", "_DIGEST", "_HEAD", "_SELF_DIGEST")):
        assert type(value) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", value)
        return
    raise AssertionError("untyped exported field: " + name)

repo = Path.cwd().resolve(strict=True)
assert (repo / ".git").exists()
handoff_path = repo_path(repo, sys.argv[1])
milestone = safe_text(sys.argv[2])
expected_task, expected_role, expected_dimensions, ordered_fields = HANDOFF_CONTRACTS[milestone]
raw = handoff_path.read_bytes()
value = parse_json(raw, canonical_required=True)
assert tuple(value) == tuple(sorted(HANDOFF_FIELDS))
assert value["record_type"] == "stage_d_e4_operator_convergence_handoff_v2"
assert type(value["schema_version"]) is int and value["schema_version"] == 2
assert type(value["producer_task"]) is int and value["producer_task"] == expected_task
assert value["producer_milestone"] == milestone
for field in ("base_commit", "base_tree", "candidate_commit", "candidate_tree", "candidate_parent"):
    assert type(value[field]) is str and re.fullmatch(r"[0-9a-f]{40}", value[field])
parents = subprocess.check_output(
    ["git", "rev-list", "--parents", "-n", "1", value["candidate_commit"]], text=True,
).strip().split()
assert parents == [value["candidate_commit"], value["candidate_parent"]]
assert value["candidate_parent"] == value["base_commit"]
assert subprocess.check_output(["git", "rev-parse", value["base_commit"] + "^{tree}"], text=True).strip() == value["base_tree"]
assert subprocess.check_output(["git", "rev-parse", value["candidate_commit"] + "^{tree}"], text=True).strip() == value["candidate_tree"]
assert subprocess.check_output(["git", "show", "-s", "--format=%s", value["candidate_commit"]], text=True).rstrip("\n") == value["commit_subject"]
changed_raw = subprocess.check_output([
    "git", "diff", "--name-only", "-z", value["base_commit"], value["candidate_commit"], "--",
])
changed_paths = tuple(sorted(item.decode("utf-8") for item in changed_raw.split(b"\0") if item))
assert type(value["changed_paths"]) is list and tuple(value["changed_paths"]) == changed_paths
numstat_raw = subprocess.check_output([
    "git", "diff", "--numstat", value["base_commit"], value["candidate_commit"], "--",
])
assert value["diff_numstat_raw_sha256"] == sha256(numstat_raw)
packet = repo_path(repo, value["review_packet_path"], directory=True)
packet_md = packet / "review-packet.md"
result_path = repo_path(repo, value["review_result_path"])
assert result_path == packet / "role-review-result.json"
assert value["review_packet_raw_sha256"] == sha256(packet_md.read_bytes())
result_raw = result_path.read_bytes()
assert value["review_result_raw_sha256"] == sha256(result_raw)
validated = subprocess.run([
    sys.executable, "starter-pack/project/.agents/scripts/validate-role-review-packet.py",
    "--root", ".", "--packet", value["review_packet_path"], "--risk-tier", "high",
    "--require-result", "--format", "json",
], cwd=repo, check=False, capture_output=True, text=True)
assert validated.returncode == 0 and json.loads(validated.stdout)["status"] == "pass"
result = parse_json(result_raw, canonical_required=False)
assert set(result) == set(ROLE_REVIEW_RESULT_FIELDS)
assert result["role"] == value["review_role"] == expected_role
assert result["verdict"] == value["review_machine_verdict"] == "pass"
dimension_rows = result["dimension_verdicts"]
assert type(dimension_rows) is list and all(type(row) is dict and set(row) == set(REVIEW_DIMENSION_FIELDS) for row in dimension_rows)
assert tuple(row["dimension"] for row in dimension_rows) == expected_dimensions
assert all(row["verdict"] == "PASS" for row in dimension_rows)
assert value["required_dimension_verdicts"] == dimension_rows
for field in ("critical_findings", "high_findings", "medium_findings"):
    assert type(result[field]) is int and result[field] == value[field] == 0
assert result["findings"] == []
report = repo_path(repo, value["implementer_report_path"])
assert value["implementer_report_raw_sha256"] == sha256(report.read_bytes())
artifacts = value["evidence_artifacts"]
assert type(artifacts) is list and artifacts
assert len({row["name"] for row in artifacts}) == len(artifacts)
artifact_names = set()
for row in artifacts:
    assert type(row) is dict and tuple(row) == tuple(sorted(HANDOFF_EVIDENCE_FIELDS))
    artifact_names.add(safe_text(row["name"]))
    evidence_path = repo_path(repo, row["path"])
    assert row["raw_sha256"] == sha256(evidence_path.read_bytes())
effects = value["allowed_effect_evidence"]
assert type(effects) is list
for row in effects:
    assert type(row) is dict and tuple(row) == tuple(sorted(HANDOFF_EFFECT_EVIDENCE_FIELDS))
    safe_text(row["effect_class"])
    assert type(row["observed_count"]) is int and row["observed_count"] >= 0
    effect_path = repo_path(repo, row["path"])
    assert row["raw_sha256"] == sha256(effect_path.read_bytes())
required_evidence = EXTERNAL_EVIDENCE.get(milestone, ())
assert set(required_evidence).issubset(artifact_names)
if required_evidence:
    assert effects
assert type(value["values"]) is dict and tuple(value["values"]) == tuple(sorted(ordered_fields))
for name in ordered_fields:
    validate_export(name, value["values"][name])
for packet_field in ("C3_REVIEW_PACKET_PATH", "C4_REVIEW_PACKET_PATH"):
    if packet_field in value["values"]:
        assert value["values"][packet_field] == value["review_packet_path"]
claimed = value["self_digest"]
assert type(claimed) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", claimed)
value["self_digest"] = ""
assert claimed == sha256(canonical(value))
for name in ordered_fields:
    sys.stdout.buffer.write(value["values"][name].__str__().encode("utf-8") + b"\0")
```

Every Bash consumer copies this literal binder into its task step and calls only the exact predecessor cases it names. The `mapfile` cardinality guard converts helper failure into a hard stop. Every uppercase value is assigned by explicit array index; there is no `eval`, `source`, shell-generated command, quoting protocol, or unassigned exported value.

```bash
bind_reviewed_handoff() {
  local milestone=$1 handoff_path=$2
  local handoff_reader=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/contracts/reviewed-handoff-consumer-v2.py
  local -a handoff_values=()
  mapfile -d '' -t handoff_values < <(python3 "$handoff_reader" "$handoff_path" "$milestone")
  case "$milestone" in
    C0N)
      test "${#handoff_values[@]}" -eq 4 || return 1
      C0N_PLAN_COMMIT=${handoff_values[0]}; C0N_PLAN_TREE=${handoff_values[1]}
      C0N_PLAN_BLOB_OID=${handoff_values[2]}; C0N_PLAN_RAW_SHA256=${handoff_values[3]}
      ;;
    CS)
      test "${#handoff_values[@]}" -eq 15 || return 1
      CS_REVIEWED_COMMIT=${handoff_values[0]}; CS_REVIEWED_TREE=${handoff_values[1]}
      CS_ADAPTER_BLOB_OID=${handoff_values[2]}; CS_ADAPTER_RAW_SHA256=${handoff_values[3]}
      CS_COORDINATOR_BLOB_OID=${handoff_values[4]}; CS_COORDINATOR_RAW_SHA256=${handoff_values[5]}
      CS_G10_BLOB_OID=${handoff_values[6]}; CS_G10_RAW_SHA256=${handoff_values[7]}
      CS_TRANSPORT_BLOB_OID=${handoff_values[8]}; CS_TRANSPORT_RAW_SHA256=${handoff_values[9]}
      CS_TEST_FQN_LIST_SHA256=${handoff_values[10]}; CS_FULL_FQN_COUNT=${handoff_values[11]}
      CS_FULL_FQN_LIST_SHA256=${handoff_values[12]}; CS_FULL_SKIP_FQN_LIST_SHA256=${handoff_values[13]}
      ROOT3_DIGEST=${handoff_values[14]}
      ;;
    CO)
      test "${#handoff_values[@]}" -eq 15 || return 1
      CO_REVIEWED_COMMIT=${handoff_values[0]}; CO_REVIEWED_TREE=${handoff_values[1]}
      CO_CLI_BLOB_OID=${handoff_values[2]}; CO_CLI_RAW_SHA256=${handoff_values[3]}
      CO_HELPER_BLOB_OID=${handoff_values[4]}; CO_HELPER_RAW_SHA256=${handoff_values[5]}
      CO_TEST_FQN_LIST_SHA256=${handoff_values[6]}; CO_FULL_FQN_COUNT=${handoff_values[7]}
      CO_FULL_FQN_LIST_SHA256=${handoff_values[8]}; CO_FULL_SKIP_FQN_LIST_SHA256=${handoff_values[9]}
      CO_FULL_SKIP_COUNT=${handoff_values[10]}; CO_STALE_FAIL_FQN_LIST_SHA256=${handoff_values[11]}
      CO_STALE_ERROR_FQN_LIST_SHA256=${handoff_values[12]}
      CO_SELECTED_SLOT_FIELDS_SHA256=${handoff_values[13]}; ROOT3_DIGEST=${handoff_values[14]}
      ;;
    C1)
      test "${#handoff_values[@]}" -eq 15 || return 1
      C1_REVIEWED_COMMIT=${handoff_values[0]}; C1_REVIEWED_TREE=${handoff_values[1]}
      C1_FROZEN_INPUTS_BLOB_OID=${handoff_values[2]}; C1_BASELINE_ARTIFACT_RAW_SHA256=${handoff_values[3]}
      C1_PROTOCOL_OWNER_SET_DIGEST=${handoff_values[4]}; C1_AUXILIARY_SOURCE_SET_DIGEST=${handoff_values[5]}
      C1_SOURCE_ORACLE_SET_DIGEST=${handoff_values[6]}; C1_INDEPENDENT_VERIFIER_BLOB_OID=${handoff_values[7]}
      C1_FULL_FQN_COUNT=${handoff_values[8]}; C1_FULL_FQN_LIST_SHA256=${handoff_values[9]}
      C1_FULL_SKIP_COUNT=${handoff_values[10]}; C1_FULL_SKIP_FQN_LIST_SHA256=${handoff_values[11]}
      C1_STALE_FAIL_FQN_LIST_SHA256=${handoff_values[12]}; C1_STALE_ERROR_FQN_LIST_SHA256=${handoff_values[13]}
      ROOT3_DIGEST=${handoff_values[14]}
      ;;
    C2)
      test "${#handoff_values[@]}" -eq 8 || return 1
      C2_REVIEWED_COMMIT=${handoff_values[0]}; C2_REVIEWED_TREE=${handoff_values[1]}
      C2_SCOPE_BLOB_OID=${handoff_values[2]}; C2_SCOPE_RAW_SHA256=${handoff_values[3]}
      C2_EXACT25_PATH_LIST_SHA256=${handoff_values[4]}; C2_STAGED18_PATH_LIST_SHA256=${handoff_values[5]}
      C2_ASSIGNMENT_FQN_LIST_SHA256=${handoff_values[6]}; ROOT3_DIGEST=${handoff_values[7]}
      ;;
    C3)
      test "${#handoff_values[@]}" -eq 22 || return 1
      C3_REVIEWED_COMMIT=${handoff_values[0]}; C3_REVIEWED_TREE=${handoff_values[1]}
      C3_STAGED18_TREE=${handoff_values[2]}; C3_STAGED18_PATH_LIST_SHA256=${handoff_values[3]}
      C3_EXACT25_PATH_LIST_SHA256=${handoff_values[4]}; C3_RUNTIME_CLOSURE_DIGEST=${handoff_values[5]}
      C3_TEST_ORACLE_SET_DIGEST=${handoff_values[6]}; C3_GENERATOR_BLOB_OID=${handoff_values[7]}
      C3_ARTIFACT_SET_DIGEST=${handoff_values[8]}; C3_CLI_BLOB_OID=${handoff_values[9]}
      C3_CLI_RAW_SHA256=${handoff_values[10]}; C3_HELPER_BLOB_OID=${handoff_values[11]}
      C3_HELPER_RAW_SHA256=${handoff_values[12]}; C3_FULL_FQN_COUNT=${handoff_values[13]}
      C3_FULL_FQN_LIST_SHA256=${handoff_values[14]}; C3_FULL_SKIP_COUNT=${handoff_values[15]}
      C3_FULL_SKIP_FQN_LIST_SHA256=${handoff_values[16]}; C3_REVIEW_PACKET_PATH=${handoff_values[17]}
      C3_FULL_FQN_PACKET_RELATIVE_PATH=${handoff_values[18]}
      C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH=${handoff_values[19]}; C3_FQN_LIST_FORMAT_VERSION=${handoff_values[20]}
      ROOT3_DIGEST=${handoff_values[21]}
      ;;
    C4)
      test "${#handoff_values[@]}" -eq 17 || return 1
      C4_REVIEWED_COMMIT=${handoff_values[0]}; C4_REVIEWED_TREE=${handoff_values[1]}
      C4_BINDING_RAW_SHA256=${handoff_values[2]}; C4_MANIFEST_RAW_SHA256=${handoff_values[3]}
      C4_RECEIPT_RAW_SHA256=${handoff_values[4]}; C4_HANDOFF_RAW_SHA256=${handoff_values[5]}
      C4_EVIDENCE_SET_DIGEST=${handoff_values[6]}; C4_CLONE_TREE=${handoff_values[7]}
      C4_REPLAY_FQN_COUNT=${handoff_values[8]}; C4_REPLAY_FQN_LIST_SHA256=${handoff_values[9]}
      C4_REPLAY_SKIP_COUNT=${handoff_values[10]}; C4_REPLAY_SKIP_FQN_LIST_SHA256=${handoff_values[11]}
      C4_REVIEW_PACKET_PATH=${handoff_values[12]}; C4_SOURCE_FQN_PACKET_RELATIVE_PATH=${handoff_values[13]}
      C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH=${handoff_values[14]}
      C4_FQN_LIST_FORMAT_VERSION=${handoff_values[15]}; ROOT3_DIGEST=${handoff_values[16]}
      ;;
    C5)
      test "${#handoff_values[@]}" -eq 9 || return 1
      C5_PUSHED_COMMIT=${handoff_values[0]}; C5_PUSHED_TREE=${handoff_values[1]}
      C5_REVIEW_COMMIT=${handoff_values[2]}; C5_REVIEW_TREE=${handoff_values[3]}
      C5_REMOTE_REVIEW_BLOB_OID=${handoff_values[4]}; C5_REMOTE_REVIEW_RAW_SHA256=${handoff_values[5]}
      C5_OBJECT_MANIFEST_RAW_SHA256=${handoff_values[6]}; C5_REMOTE_AFTER_OID=${handoff_values[7]}
      ROOT3_DIGEST=${handoff_values[8]}
      ;;
    C6)
      test "${#handoff_values[@]}" -eq 8 || return 1
      C6_REVIEWED_COMMIT=${handoff_values[0]}; C6_REVIEWED_TREE=${handoff_values[1]}
      C6_REPLAY_FQN_COUNT=${handoff_values[2]}; C6_REPLAY_FQN_LIST_SHA256=${handoff_values[3]}
      C6_REPLAY_SKIP_COUNT=${handoff_values[4]}; C6_REPLAY_SKIP_FQN_LIST_SHA256=${handoff_values[5]}
      C6_PROVENANCE_DIGEST=${handoff_values[6]}; ROOT3_DIGEST=${handoff_values[7]}
      ;;
    C7)
      test "${#handoff_values[@]}" -eq 31 || return 1
      C7_REVIEWED_COMMIT=${handoff_values[0]}; C7_REVIEWED_TREE=${handoff_values[1]}
      C7_OPERATOR_HANDOFF_BLOB_OID=${handoff_values[2]}; C7_OPERATOR_HANDOFF_RAW_SHA256=${handoff_values[3]}
      C7_TASK12_PACKET_PATH=${handoff_values[4]}; C7_TASK12_PACKET_RAW_SHA256=${handoff_values[5]}
      C7_TASK12_PACKET_SELF_DIGEST=${handoff_values[6]}; C7_HOST_BINDING_PATH=${handoff_values[7]}
      C7_HOST_BINDING_RAW_SHA256=${handoff_values[8]}; C7_HOST_BINDING_SELF_DIGEST=${handoff_values[9]}
      C7_CLI_BLOB_OID=${handoff_values[10]}; C7_CLI_RAW_SHA256=${handoff_values[11]}
      C7_HELPER_BLOB_OID=${handoff_values[12]}; C7_HELPER_RAW_SHA256=${handoff_values[13]}
      C7_FIXED_ROOT=${handoff_values[14]}; C7_REPOSITORY_UID=${handoff_values[15]}
      C7_REPOSITORY_GID=${handoff_values[16]}; C7_AUTHORITY_SOCKET_PATH=${handoff_values[17]}
      C7_HOST_FACTS_DIGEST=${handoff_values[18]}; C7_SHA256SUMS_RAW_SHA256=${handoff_values[19]}
      C7_SUDO_PATH=${handoff_values[20]}; C7_SUDO_RAW_SHA256=${handoff_values[21]}
      C7_SUDO_OWNER_UID=${handoff_values[22]}; C7_SUDO_OWNER_GID=${handoff_values[23]}
      C7_SUDO_MODE=${handoff_values[24]}; C7_PYTHON_PATH=${handoff_values[25]}
      C7_PYTHON_RAW_SHA256=${handoff_values[26]}; C7_PYTHON_OWNER_UID=${handoff_values[27]}
      C7_PYTHON_OWNER_GID=${handoff_values[28]}; C7_PYTHON_MODE=${handoff_values[29]}
      ROOT3_DIGEST=${handoff_values[30]}
      ;;
    C8)
      test "${#handoff_values[@]}" -eq 12 || return 1
      C8_REVIEWED_COMMIT=${handoff_values[0]}; C8_REVIEWED_TREE=${handoff_values[1]}
      C8_RELEASE_BLOB_OID=${handoff_values[2]}; C8_RELEASE_RAW_SHA256=${handoff_values[3]}
      C8_ACTIVE_STATE_SELF_DIGEST=${handoff_values[4]}; C8_AUTHORITY_HEAD=${handoff_values[5]}
      C8_CANARY_LEDGER_HEAD=${handoff_values[6]}; C8_CANARY_LEDGER_SELF_DIGEST=${handoff_values[7]}
      C8_SCREEN_LEDGER_HEAD=${handoff_values[8]}; C8_SCREEN_LEDGER_SELF_DIGEST=${handoff_values[9]}
      C8_INSTALLED_FILE_SET_DIGEST=${handoff_values[10]}; ROOT3_DIGEST=${handoff_values[11]}
      ;;
    C9)
      test "${#handoff_values[@]}" -eq 12 || return 1
      C9_REVIEWED_COMMIT=${handoff_values[0]}; C9_REVIEWED_TREE=${handoff_values[1]}
      C9_RESULT_BLOB_OID=${handoff_values[2]}; C9_RESULT_RAW_SHA256=${handoff_values[3]}
      C9_ACTION_ID=${handoff_values[4]}; C9_TERMINAL_RAW_SHA256=${handoff_values[5]}
      C9_JOURNAL_HEAD_RAW_SHA256=${handoff_values[6]}; C9_AUTHORITY_HEAD=${handoff_values[7]}
      C9_CANARY_LEDGER_HEAD=${handoff_values[8]}; C9_SCREEN_LEDGER_HEAD=${handoff_values[9]}
      C9_CANARY_RECEIPT_RAW_SHA256=${handoff_values[10]}; ROOT3_DIGEST=${handoff_values[11]}
      ;;
    C10)
      test "${#handoff_values[@]}" -eq 12 || return 1
      C10_REVIEWED_COMMIT=${handoff_values[0]}; C10_REVIEWED_TREE=${handoff_values[1]}
      C10_ADMISSION_BLOB_OID=${handoff_values[2]}; C10_ADMISSION_RAW_SHA256=${handoff_values[3]}
      C10_ACTION_ID=${handoff_values[4]}; C10_TERMINAL_RAW_SHA256=${handoff_values[5]}
      C10_JOURNAL_HEAD_RAW_SHA256=${handoff_values[6]}; C10_VERIFICATION_TIME_UTC=${handoff_values[7]}
      C10_AUTHORITY_STATE_RAW_SHA256=${handoff_values[8]}; C10_CANARY_LEDGER_RAW_SHA256=${handoff_values[9]}
      C10_SCREEN_LEDGER_RAW_SHA256=${handoff_values[10]}; ROOT3_DIGEST=${handoff_values[11]}
      ;;
    C11-preclose)
      test "${#handoff_values[@]}" -eq 14 || return 1
      C11_PRECLOSE_REVIEWED_COMMIT=${handoff_values[0]}; C11_PRECLOSE_REVIEWED_TREE=${handoff_values[1]}
      C11_PRECLOSE_AGGREGATE_BLOB_OID=${handoff_values[2]}; C11_PRECLOSE_AGGREGATE_RAW_SHA256=${handoff_values[3]}
      C11_PRECLOSE_ACTION_ID=${handoff_values[4]}; C11_PRECLOSE_TERMINAL_RAW_SHA256=${handoff_values[5]}
      C11_PRECLOSE_JOURNAL_HEAD_RAW_SHA256=${handoff_values[6]}; C11_OPEN_H2_AUTHORITY_HEAD=${handoff_values[7]}
      C11_OPEN_H2_SCREEN_LEDGER_HEAD=${handoff_values[8]}; C11_SELECTED_SLOT_COUNT=${handoff_values[9]}
      C11_ATTEMPT_RECORD_COUNT=${handoff_values[10]}; C11_SCREEN_CALL_COUNT=${handoff_values[11]}
      C11_GENERATION_CALL_COUNT=${handoff_values[12]}; ROOT3_DIGEST=${handoff_values[13]}
      ;;
    C11-close)
      test "${#handoff_values[@]}" -eq 11 || return 1
      C11_CLOSE_REVIEWED_COMMIT=${handoff_values[0]}; C11_CLOSE_REVIEWED_TREE=${handoff_values[1]}
      C11_CLOSE_RESULT_BLOB_OID=${handoff_values[2]}; C11_CLOSE_RESULT_RAW_SHA256=${handoff_values[3]}
      C11_AGGREGATE_REVIEW_RAW_SHA256=${handoff_values[4]}; C11_CLOSE_ACTION_ID=${handoff_values[5]}
      C11_CLOSE_TERMINAL_RAW_SHA256=${handoff_values[6]}; C11_FINAL_AUTHORITY_HEAD=${handoff_values[7]}
      C11_FINAL_SCREEN_LEDGER_HEAD=${handoff_values[8]}; C11_CLOSE_CALL_COUNT=${handoff_values[9]}
      ROOT3_DIGEST=${handoff_values[10]}
      ;;
    *) return 1 ;;
  esac
}
```

Each producer builds the v2 handoff only after its result review exists. It hashes the actual packet/result/report/evidence bytes, records the exact standard packet-relative evidence names, and then reruns the same helper against the finished handoff. A missing result, packet validator failure, extra/missing dimension, result-role drift, Git object/parent/subject/path/numstat mismatch, evidence mutation, value type drift, bad cardinality, control byte, or self-digest mismatch stops before any successor write.

## External One-Use Authorization Rule

| milestone | review package is derived from | authorized effect | mandatory terminal condition |
|---|---|---|---|
| C5 | reviewed C4 source plus fresh remote start | one non-force push to one ref | exact remote receipt or STOP; no retry |
| C8 | reviewed C7 package plus freshly revalidated host facts | exact installed-file list and one initial release | dual-ledger locked state, review evidence, STOP |
| C9 | reviewed C8 state | `c9-canary` once | one counted Canary, handoff, STOP |
| C10 | reviewed C9 state | `c10-screen-admission` once | byte-equal state, zero execution effects, STOP |
| C11-preclose | reviewed C10 state | `c11-screen-preclose` once | open H2 exact-40 aggregate, no close, STOP |
| C11-close | frozen aggregate plus independent aggregate review | `c11-screen-close` once | conditional one close, final STOP |

The review record is consumed once. Drift, nonzero exit, STOP result, missing terminal result, ambiguous remote/host/Authority state, or recovery requirement freezes evidence and blocks. A recovery observation requires a new action id, new package, and new expert PASS; it cannot execute the original action again.

## CO Closed Package, Journal, and Interface Contract

The public CLI grammar is exactly:

```text
python3 -m tools.ghb_phase1b.authority_deployment_cli stage-d-e4-operator OPERATION --envelope ABS --result-root ABS
```

`OPERATION` is one of `c9-canary`, `c10-screen-admission`, `c11-screen-preclose`, or `c11-screen-close`. There are no other flags, environment selectors, import strings, callbacks, phase/slot/count/digest/time/head/review arguments, fake-mode switches, or output filename arguments.

Canonical JSON is UTF-8 NFC, exact built-in JSON (`dict/list/str/int/bool/null`), no floats or subclasses, duplicate-key rejecting, `sort_keys=True`, separators `(',', ':')`, `ensure_ascii=False`, and no trailing LF. A digest is `sha256:` plus the lowercase SHA-256 hex of the actual raw bytes. Every input path is absolute/canonical, has no symlink component, is opened descriptor-relative with `O_NOFOLLOW|O_CLOEXEC`, is a regular single-link file, and is read once. Raw digest verification happens before parsing; operation code consumes only that parsed snapshot.

The manifest is the only location containing executable values. Review and envelope contain raw digests and derived binding digests, never a second inline copy of source/argv/target/input values. `load_operator_execution_package` creates one `ParsedOperatorManifest`; every operation reads `package.manifest` and `package.inputs` and is forbidden to parse `manifest_raw_bytes` or any input raw bytes again.

```python
OPERATOR_MANIFEST_FIELDS = (
    "record_type", "schema_version", "action_id", "operation", "source_commit_oid",
    "source_tree_oid", "runtime_closure_digest", "cli_path", "cli_git_blob_oid", "cli_raw_sha256", "helper_path",
    "helper_git_blob_oid", "helper_raw_sha256", "python_executable", "module_name",
    "argv", "cwd", "target_identity", "fixed_root", "authority_socket_path",
    "repository_uid", "repository_gid", "input_files", "allowed_effect_classes",
    "effect_bindings", "before_state_roles", "result_root", "journal_contract", "expires_at_utc",
    "replay_identity", "recovery_of", "self_digest",
)

OPERATOR_REVIEW_FIELDS = (
    "record_type", "schema_version", "review_id", "manifest_path",
    "manifest_raw_sha256", "execution_binding_digest", "spec_verdict",
    "quality_verdict", "security_verdict", "critical_findings", "high_findings",
    "medium_findings", "decision", "one_use", "issued_at_utc", "not_after_utc",
    "reviewer_identity_digest", "self_digest",
)

OPERATOR_ENVELOPE_FIELDS = (
    "record_type", "schema_version", "envelope_id", "manifest_path",
    "manifest_raw_sha256", "review_path", "review_raw_sha256",
    "execution_binding_digest", "one_use_token_digest", "self_digest",
)

INPUT_FILE_FIELDS = ("role", "path", "raw_sha256")
AUTHORIZED_EFFECT_BINDING_FIELDS = (
    "effect_class", "target_path", "before_raw_sha256", "after_raw_sha256",
    "previous_head", "new_head", "before_phase_state", "before_checkpoint",
    "after_phase_state", "after_checkpoint", "aggregate_raw_sha256",
    "aggregate_review_raw_sha256",
)
JOURNAL_CONTRACT_FIELDS = (
    "events_directory_name", "event_name_pattern", "success_name", "stop_name",
    "file_mode", "directory_mode",
)
RECOVERY_OF_FIELDS = (
    "action_id", "result_root_raw_sha256", "journal_head_raw_sha256",
)
```

Record types are `stage_d_e4_operator_action_manifest_v1`, `stage_d_e4_operator_action_review_v1`, and `stage_d_e4_operator_execution_envelope_v1`, each schema 1. `journal_contract` is exactly `events`, regex `[0-9]{8}-[a-z0-9-]+\\.json`, `operator-success-v1.json`, `operator-stop-v1.json`, file mode `384` (0600), directory mode `448` (0700). `recovery_of` is null for an action and a closed `{action_id,result_root_raw_sha256,journal_head_raw_sha256}` object only for a newly authorized recovery observation.

The execution binding digest is computed from this exact canonical object derived from the manifest, so review and envelope bind the values without duplicating them:

```python
EXECUTION_BINDING_FIELDS = (
    "action_id", "operation", "source_commit_oid", "source_tree_oid",
    "runtime_closure_digest", "cli_path", "cli_git_blob_oid", "cli_raw_sha256", "helper_path",
    "helper_git_blob_oid", "helper_raw_sha256", "python_executable",
    "module_name", "argv", "cwd", "target_identity", "fixed_root",
    "authority_socket_path", "repository_uid", "repository_gid", "input_files",
    "allowed_effect_classes", "effect_bindings", "before_state_roles", "result_root",
    "journal_contract", "expires_at_utc", "replay_identity", "recovery_of",
    "self_digest",
)
```

### CO typed input records

Operation input roles are closed and ordered:

| operation | exact ordered `input_files.role` values |
|---|---|
| `c9-canary` | `task12_release`, `authority_state_before`, `canary_ledger_before`, `screen_ledger_before`, `authorization_packet`, `validation_context`, `verification_time`, `canary_slot`, `evidence_root`, `adapter_config`, `screen_schedule` |
| `c10-screen-admission` | `task13_canary_result`, `authority_state_before`, `canary_ledger_before`, `screen_ledger_before`, `operator_risk_acceptance`, `operator_risk_bindings`, `verification_time` |
| `c11-screen-preclose` | `task14_admission`, `authority_state_before`, `canary_ledger_before`, `screen_ledger_before`, `authorization_packet`, `validation_context`, `verification_time`, `screen_schedule`, `decision_contract`, `evidence_roots`, `adapter_config` |
| `c11-screen-close` | `screen_preclose_aggregate`, `screen_preclose_review`, `authority_state_before`, `screen_ledger_before` |

The allowed effect-class order is also closed. In particular, close authorizes all and only the three mutations it needs:

```python
OPERATION_ALLOWED_EFFECT_CLASSES = {
    "c9-canary": (
        "authority_transition", "canary_ledger_transition",
        "canary_invocation", "result_journal_write",
    ),
    "c10-screen-admission": ("read_only_verification", "result_journal_write"),
    "c11-screen-preclose": (
        "authority_transition", "screen_ledger_transition",
        "screen_invocation", "result_journal_write",
    ),
    "c11-screen-close": (
        "authority_close_transition",
        "screen_ledger_open_h2_to_closed_transition",
        "result_journal_write",
    ),
}
```

For `c11-screen-close`, `effect_bindings` has exactly three rows in that order. Row one binds the reviewed Authority before/after raw SHA-256, previous/new head, `open/H2→closed/closed`, and aggregate/review digests. Row two binds the Screen-ledger before/after raw SHA-256, previous/new ledger head, the same exact phase/checkpoint transition, and the same aggregate/review digests. Row three binds the private result-journal terminal target, absent-before state, exact journal contract and reviewed terminal decision; its `before_raw_sha256`, future `after_raw_sha256`, heads and phases/checkpoints are all exactly null, while both aggregate/review digests are non-null. The manifest and package core contain no terminal raw digest, terminal self digest, final journal head or package digest. The action review hashes this acyclic manifest; preflight independently derives the two external successor rows and rejects any missing, extra, reordered, guessed-terminal-digest or drifted row before close.

Every role is a canonical wrapper whose raw bytes are verified before its one parse. These are the exact role schemas; the `parser` column is the literal `role` argument to `parse_operator_input_value`, so there is no caller-selected type, open mapping, or fallback.

```python
TASK12_RELEASE_INPUT_FIELDS = (
    "record_type", "schema_version", "action_id", "source_commit_oid",
    "source_tree_oid", "cli_raw_sha256", "helper_raw_sha256", "fixed_root",
    "authority_socket_path", "authority_head", "canary_ledger_head",
    "screen_ledger_head", "canary_counted_calls", "screen_counted_calls",
    "generation_call_count", "self_digest",
)
AUTHORITY_STATE_INPUT_FIELDS = (
    "record_type", "schema_version", "state_raw_sha256", "authority_head",
    "generation", "canary_phase", "canary_checkpoint", "canary_permit_digest",
    "screen_phase", "screen_checkpoint", "screen_permit_digest", "self_digest",
)
LEDGER_STATE_INPUT_FIELDS = (
    "record_type", "schema_version", "authorization_phase", "ledger_raw_sha256",
    "ledger_head", "phase_state", "checkpoint", "schedule_digest",
    "slot_cap", "counted_call_count", "generation_call_count", "permit_digest",
    "self_digest",
)
AUTHORIZATION_PACKET_INPUT_FIELDS = (
    "record_type", "schema_version", "authorization_phase", "generation",
    "source_commit_oid", "source_tree_oid", "route_digest", "schedule_digest",
    "policy_digest", "authority_binding_digest", "self_digest",
)
VALIDATION_CONTEXT_INPUT_FIELDS = (
    "record_type", "schema_version", "task_id", "generation", "source_root",
    "source_commit_oid", "source_tree_oid", "runtime_closure_digest",
    "validation_context_digest", "self_digest",
)
VERIFICATION_TIME_INPUT_FIELDS = (
    "record_type", "schema_version", "value_utc", "self_digest",
)
CANARY_SLOT_INPUT_FIELDS = (
    "record_type", "schema_version", "slot_id", "attempt_ordinal",
    "schedule_digest", "self_digest",
)
EVIDENCE_ROOT_INPUT_FIELDS = (
    "record_type", "schema_version", "path", "source_commit_oid",
    "source_tree_oid", "binding_digest", "self_digest",
)
ADAPTER_ENVIRONMENT_ENTRY_FIELDS = ("name", "value")
ADAPTER_CONFIG_INPUT_FIELDS = (
    "record_type", "schema_version", "adapter_kind", "command_argv",
    "environment", "timeout_seconds", "working_directory", "self_digest",
)
SCREEN_SCHEDULE_INPUT_FIELDS = (
    "record_type", "schema_version", "schedule_digest", "slots",
    "slot_count", "self_digest",
)
TASK13_CANARY_RESULT_INPUT_FIELDS = (
    "record_type", "schema_version", "action_id", "result_raw_sha256",
    "authority_head", "canary_ledger_head", "screen_ledger_head",
    "canary_receipt_raw_sha256", "canary_counted_calls",
    "screen_counted_calls", "generation_call_count", "mandatory_stop",
    "self_digest",
)
RISK_ACCEPTANCE_INPUT_FIELDS = (
    "record_type", "schema_version", "acceptance_id", "authorization_phase",
    "accepted_at_utc", "expires_at_utc", "risk_digest", "self_digest",
)
RISK_BINDINGS_INPUT_FIELDS = (
    "record_type", "schema_version", "source_commit_oid", "source_tree_oid",
    "authority_head", "canary_ledger_head", "screen_ledger_head",
    "operator_digest", "schedule_digest", "self_digest",
)
TASK14_ADMISSION_INPUT_FIELDS = (
    "record_type", "schema_version", "action_id", "admission_raw_sha256",
    "verification_time_utc", "authority_state_raw_sha256",
    "canary_ledger_raw_sha256", "screen_ledger_raw_sha256",
    "state_byte_equal", "execution_effect_count", "mandatory_stop", "self_digest",
)
DECISION_CONTRACT_INPUT_FIELDS = (
    "record_type", "schema_version", "decision_contract_digest",
    "replacement_rule", "replacement_cap_per_slot", "attempt_cap_per_slot",
    "selected_slot_count", "screen_call_cap", "generation_call_cap", "self_digest",
)
EVIDENCE_ROOT_ENTRY_FIELDS = ("slot_id", "path", "binding_digest")
EFFECT_COUNTER_ENTRY_FIELDS = ("effect_class", "observed_count")
ABSENCE_PROOF_FIELDS = (
    "generation_42_absent", "screen_call_41_absent",
    "third_attempt_absent", "second_replacement_absent",
)
PRECLOSE_EFFECT_COUNTER_CLASSES = (
    "authority_transition", "screen_ledger_transition",
    "screen_invocation", "result_journal_write",
)
EVIDENCE_ROOTS_INPUT_FIELDS = (
    "record_type", "schema_version", "roots", "root_count", "self_digest",
)
SELECTED_SLOT_FIELDS = (
    "position", "slot_id", "original_attempt_ordinal",
    "replacement_attempt_ordinal", "replacement_eligibility_digest",
    "selected_attempt_ordinal", "selected_report_path",
    "selected_report_raw_sha256", "selected_receipt_path",
    "selected_receipt_raw_sha256", "invocation_started", "counted_screen_call",
)
PRECLOSE_AGGREGATE_INPUT_FIELDS = (
    "record_type", "schema_version", "action_id", "c10_admission_raw_sha256",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "execution_binding_digest", "terminal_raw_sha256",
    "journal_head_raw_sha256", "source_commit_oid", "source_tree_oid",
    "cli_git_blob_oid", "cli_raw_sha256", "helper_git_blob_oid",
    "helper_raw_sha256", "schedule_digest", "decision_contract_digest",
    "authority_head_before", "authority_head_open_h2",
    "screen_ledger_head_before", "screen_ledger_head_open_h2",
    "selected_slot_count", "attempt_record_count", "selected_slots",
    "counted_screen_calls", "generation_call_count", "phase_status",
    "checkpoint", "absence_proofs", "close_call_count", "effect_counters",
    "mandatory_stop", "self_digest",
)
PRECLOSE_REVIEW_INPUT_FIELDS = (
    "record_type", "schema_version", "review_id", "aggregate_path",
    "aggregate_raw_sha256", "aggregate_self_digest", "source_commit_oid",
    "source_tree_oid", "cli_raw_sha256", "helper_raw_sha256",
    "authority_head_open_h2", "screen_ledger_head_open_h2",
    "selected_slot_count", "attempt_record_count", "counted_screen_calls",
    "generation_call_count", "spec_verdict", "quality_verdict",
    "security_verdict", "critical_findings", "high_findings",
    "medium_findings", "decision", "reviewer_identity_digest",
    "issued_at_utc", "self_digest",
)

ROLE_SCHEMA = {
    "task12_release": ("stage_d_e4_operator_input_task12_release_v1", TASK12_RELEASE_INPUT_FIELDS, "Task12ReleaseInput"),
    "authority_state_before": ("stage_d_e4_operator_input_authority_state_v1", AUTHORITY_STATE_INPUT_FIELDS, "AuthorityStateInput"),
    "canary_ledger_before": ("stage_d_e4_operator_input_canary_ledger_v1", LEDGER_STATE_INPUT_FIELDS, "LedgerStateInput"),
    "screen_ledger_before": ("stage_d_e4_operator_input_screen_ledger_v1", LEDGER_STATE_INPUT_FIELDS, "LedgerStateInput"),
    "authorization_packet": ("stage_d_e4_operator_input_authorization_packet_v1", AUTHORIZATION_PACKET_INPUT_FIELDS, "AuthorizationPacketInput"),
    "validation_context": ("stage_d_e4_operator_input_validation_context_v1", VALIDATION_CONTEXT_INPUT_FIELDS, "ValidationContextInput"),
    "verification_time": ("stage_d_e4_operator_input_verification_time_v1", VERIFICATION_TIME_INPUT_FIELDS, "VerificationTimeInput"),
    "canary_slot": ("stage_d_e4_operator_input_canary_slot_v1", CANARY_SLOT_INPUT_FIELDS, "CanarySlotInput"),
    "evidence_root": ("stage_d_e4_operator_input_evidence_root_v1", EVIDENCE_ROOT_INPUT_FIELDS, "EvidenceRootInput"),
    "adapter_config": ("stage_d_e4_operator_input_adapter_config_v1", ADAPTER_CONFIG_INPUT_FIELDS, "AdapterConfigInput"),
    "screen_schedule": ("stage_d_e4_operator_input_screen_schedule_v1", SCREEN_SCHEDULE_INPUT_FIELDS, "ScreenScheduleInput"),
    "task13_canary_result": ("stage_d_e4_operator_input_task13_canary_result_v1", TASK13_CANARY_RESULT_INPUT_FIELDS, "Task13CanaryResultInput"),
    "operator_risk_acceptance": ("stage_d_e4_operator_input_risk_acceptance_v1", RISK_ACCEPTANCE_INPUT_FIELDS, "RiskAcceptanceInput"),
    "operator_risk_bindings": ("stage_d_e4_operator_input_risk_bindings_v1", RISK_BINDINGS_INPUT_FIELDS, "RiskBindingsInput"),
    "task14_admission": ("stage_d_e4_operator_input_task14_admission_v1", TASK14_ADMISSION_INPUT_FIELDS, "Task14AdmissionInput"),
    "decision_contract": ("stage_d_e4_operator_input_decision_contract_v1", DECISION_CONTRACT_INPUT_FIELDS, "DecisionContractInput"),
    "evidence_roots": ("stage_d_e4_operator_input_evidence_roots_v1", EVIDENCE_ROOTS_INPUT_FIELDS, "EvidenceRootsInput"),
    "screen_preclose_aggregate": ("stage_d_e4_task15_screen_preclose_v1", PRECLOSE_AGGREGATE_INPUT_FIELDS, "ScreenPrecloseAggregateInput"),
    "screen_preclose_review": ("stage_d_e4_screen_preclose_aggregate_review_v1", PRECLOSE_REVIEW_INPUT_FIELDS, "ScreenPrecloseReviewInput"),
}
```

`PRECLOSE_AGGREGATE_INPUT_FIELDS` is byte-for-byte the same tuple as Task 13's committed `C11_PRECLOSE_FIELDS`, and its record type is the same `stage_d_e4_task15_screen_preclose_v1`. Task 14 passes those tracked bytes directly as the `screen_preclose_aggregate` input; it may not construct a second aggregate wrapper or copy selected-slot/head/count values. The cross validator resolves `input:screen_preclose_aggregate.path/raw_sha256` from that role's retained `VerifiedOperatorInput` wrapper, so the independent review binds the actual committed input bytes and path as well as their embedded self digest. Import-time and Task 2 static tests compare both field tuples and record-type literals and reject drift. Its `absence_proofs` object has exactly `ABSENCE_PROOF_FIELDS`, all four exact built-in booleans are true, and its `effect_counters` array converts to a tuple of `EffectCounterEntry` rows whose classes equal `PRECLOSE_EFFECT_COUNTER_CLASSES` in order, whose counts are exact nonnegative built-in integers, and whose counts reproduce the retained journal effects; a foreign, missing, duplicate or reordered counter row rejects locally.

The exact immutable parsed types use built-in `str`, exact built-in `int`, exact built-in `bool`, `Path`, tuples, and the named nested types only. JSON arrays are converted once to tuples; a list/dict/subclass left in a parsed object is rejected. Null permission is field- and context-qualified by the closed matrices below; an optional annotation never grants null outside its named row. Every field not named in the applicable matrix is non-null.

```python
MANIFEST_NULL_FIELDS = {
    "fresh-action": ("recovery_of",),
    "reviewed-recovery-observation": (),
}
INPUT_NULL_FIELDS = {
    ("c9-canary", "authority_state_before"): (
        "canary_permit_digest", "screen_permit_digest",
    ),
    ("c9-canary", "canary_ledger_before"): ("permit_digest",),
    ("c9-canary", "screen_ledger_before"): ("permit_digest",),
    ("c10-screen-admission", "authority_state_before"): ("screen_permit_digest",),
    ("c10-screen-admission", "canary_ledger_before"): (),
    ("c10-screen-admission", "screen_ledger_before"): ("permit_digest",),
    ("c11-screen-preclose", "authority_state_before"): ("screen_permit_digest",),
    ("c11-screen-preclose", "canary_ledger_before"): (),
    ("c11-screen-preclose", "screen_ledger_before"): ("permit_digest",),
    ("c11-screen-close", "authority_state_before"): (),
    ("c11-screen-close", "screen_ledger_before"): (),
}
SELECTED_SLOT_NULL_FIELDS = {
    "original-selected": (
        "replacement_attempt_ordinal", "replacement_eligibility_digest",
    ),
    "replacement-selected": (),
}
AUTHORIZED_EFFECT_NULL_FIELDS = {
    ("c9-canary", 0, "authority_transition"): (
        "aggregate_raw_sha256", "aggregate_review_raw_sha256",
    ),
    ("c9-canary", 1, "canary_ledger_transition"): (
        "aggregate_raw_sha256", "aggregate_review_raw_sha256",
    ),
    ("c9-canary", 2, "canary_invocation"): (
        "before_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint", "aggregate_raw_sha256",
        "aggregate_review_raw_sha256",
    ),
    ("c9-canary", 3, "result_journal_write"): (
        "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint", "aggregate_raw_sha256",
        "aggregate_review_raw_sha256",
    ),
    ("c10-screen-admission", 0, "read_only_verification"): (
        "aggregate_raw_sha256", "aggregate_review_raw_sha256",
    ),
    ("c10-screen-admission", 1, "result_journal_write"): (
        "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint", "aggregate_raw_sha256",
        "aggregate_review_raw_sha256",
    ),
    ("c11-screen-preclose", 0, "authority_transition"): (
        "aggregate_raw_sha256", "aggregate_review_raw_sha256",
    ),
    ("c11-screen-preclose", 1, "screen_ledger_transition"): (
        "aggregate_raw_sha256", "aggregate_review_raw_sha256",
    ),
    ("c11-screen-preclose", 2, "screen_invocation"): (
        "before_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint", "aggregate_raw_sha256",
        "aggregate_review_raw_sha256",
    ),
    ("c11-screen-preclose", 3, "result_journal_write"): (
        "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint", "aggregate_raw_sha256",
        "aggregate_review_raw_sha256",
    ),
    ("c11-screen-close", 0, "authority_close_transition"): (),
    ("c11-screen-close", 1, "screen_ledger_open_h2_to_closed_transition"): (),
    ("c11-screen-close", 2, "result_journal_write"): (
        "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
        "before_phase_state", "before_checkpoint", "after_phase_state",
        "after_checkpoint",
    ),
}
```

For a fresh action `recovery_of is None`; for a reviewed observation it is a non-null exact `RecoveryRef`. Authority and ledger permit nulls must equal `INPUT_NULL_FIELDS[(operation, role)]`: the c9 pre-state has both phases unbound, C10/preclose retain the committed Canary permit but Screen remains unbound, and close requires the committed Screen permit. A `SelectedSlot` has both replacement fields null together only when the original is selected; otherwise both are non-null, the replacement ordinal differs from the original, and the selected ordinal equals it. `AuthorizedEffectBinding` uses the exact operation/index/class key above, has exactly those null fields, and has every other field non-null. Journal-event nullability is governed only by `JOURNAL_EVENT_NULL_FIELDS` below, never by these manifest/input matrices.

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TypeAlias

@dataclass(frozen=True, slots=True)
class InputFileRef:
    role: str
    path: Path
    raw_sha256: str

@dataclass(frozen=True, slots=True)
class AuthorizedEffectBinding:
    effect_class: str
    target_path: Path
    before_raw_sha256: str | None
    after_raw_sha256: str | None
    previous_head: str | None
    new_head: str | None
    before_phase_state: str | None
    before_checkpoint: str | None
    after_phase_state: str | None
    after_checkpoint: str | None
    aggregate_raw_sha256: str | None
    aggregate_review_raw_sha256: str | None

@dataclass(frozen=True, slots=True)
class JournalContract:
    events_directory_name: str
    event_name_pattern: str
    success_name: str
    stop_name: str
    file_mode: int
    directory_mode: int

@dataclass(frozen=True, slots=True)
class RecoveryRef:
    action_id: str
    result_root_raw_sha256: str
    journal_head_raw_sha256: str

@dataclass(frozen=True, slots=True)
class ParsedOperatorManifest:
    record_type: str
    schema_version: int
    action_id: str
    operation: str
    source_commit_oid: str
    source_tree_oid: str
    runtime_closure_digest: str
    cli_path: Path
    cli_git_blob_oid: str
    cli_raw_sha256: str
    helper_path: Path
    helper_git_blob_oid: str
    helper_raw_sha256: str
    python_executable: Path
    module_name: str
    argv: tuple[str, ...]
    cwd: Path
    target_identity: str
    fixed_root: Path
    authority_socket_path: Path
    repository_uid: int
    repository_gid: int
    input_files: tuple[InputFileRef, ...]
    allowed_effect_classes: tuple[str, ...]
    effect_bindings: tuple[AuthorizedEffectBinding, ...]
    before_state_roles: tuple[str, ...]
    result_root: Path
    journal_contract: JournalContract
    expires_at_utc: str
    replay_identity: str
    recovery_of: RecoveryRef | None
    self_digest: str

@dataclass(frozen=True, slots=True)
class ReviewDimension:
    dimension: str
    verdict: str

@dataclass(frozen=True, slots=True)
class OperatorActionReview:
    record_type: str
    schema_version: int
    review_id: str
    manifest_path: Path
    manifest_raw_sha256: str
    execution_binding_digest: str
    spec_verdict: str
    quality_verdict: str
    security_verdict: str
    critical_findings: int
    high_findings: int
    medium_findings: int
    decision: str
    one_use: bool
    issued_at_utc: str
    not_after_utc: str
    reviewer_identity_digest: str
    self_digest: str

@dataclass(frozen=True, slots=True)
class OperatorEnvelope:
    record_type: str
    schema_version: int
    envelope_id: str
    manifest_path: Path
    manifest_raw_sha256: str
    review_path: Path
    review_raw_sha256: str
    execution_binding_digest: str
    one_use_token_digest: str
    self_digest: str

@dataclass(frozen=True, slots=True)
class SelectedSlot:
    position: int
    slot_id: str
    original_attempt_ordinal: int
    replacement_attempt_ordinal: int | None
    replacement_eligibility_digest: str | None
    selected_attempt_ordinal: int
    selected_report_path: Path
    selected_report_raw_sha256: str
    selected_receipt_path: Path
    selected_receipt_raw_sha256: str
    invocation_started: bool
    counted_screen_call: bool

@dataclass(frozen=True, slots=True)
class AdapterEnvironmentEntry:
    name: str
    value: str

@dataclass(frozen=True, slots=True)
class EvidenceRootEntry:
    slot_id: str
    path: Path
    binding_digest: str

@dataclass(frozen=True, slots=True)
class EffectCounterEntry:
    effect_class: str
    observed_count: int

@dataclass(frozen=True, slots=True)
class AbsenceProofs:
    generation_42_absent: bool
    screen_call_41_absent: bool
    third_attempt_absent: bool
    second_replacement_absent: bool

@dataclass(frozen=True, slots=True)
class Task12ReleaseInput:
    record_type: str; schema_version: int
    action_id: str; source_commit_oid: str; source_tree_oid: str
    cli_raw_sha256: str; helper_raw_sha256: str; fixed_root: Path
    authority_socket_path: Path; authority_head: str; canary_ledger_head: str
    screen_ledger_head: str; canary_counted_calls: int
    screen_counted_calls: int; generation_call_count: int; self_digest: str

@dataclass(frozen=True, slots=True)
class AuthorityStateInput:
    record_type: str; schema_version: int
    state_raw_sha256: str; authority_head: str; generation: str
    canary_phase: str; canary_checkpoint: str; canary_permit_digest: str | None
    screen_phase: str; screen_checkpoint: str; screen_permit_digest: str | None
    self_digest: str

@dataclass(frozen=True, slots=True)
class LedgerStateInput:
    record_type: str; schema_version: int
    authorization_phase: str; ledger_raw_sha256: str; ledger_head: str
    phase_state: str; checkpoint: str; schedule_digest: str
    slot_cap: int; counted_call_count: int; generation_call_count: int
    permit_digest: str | None; self_digest: str

@dataclass(frozen=True, slots=True)
class AuthorizationPacketInput:
    record_type: str; schema_version: int
    authorization_phase: str; generation: str; source_commit_oid: str
    source_tree_oid: str; route_digest: str; schedule_digest: str
    policy_digest: str; authority_binding_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class ValidationContextInput:
    record_type: str; schema_version: int
    task_id: str; generation: str; source_root: Path; source_commit_oid: str
    source_tree_oid: str; runtime_closure_digest: str
    validation_context_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class VerificationTimeInput:
    record_type: str; schema_version: int; value_utc: str; self_digest: str

@dataclass(frozen=True, slots=True)
class CanarySlotInput:
    record_type: str; schema_version: int
    slot_id: str; attempt_ordinal: int; schedule_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class EvidenceRootInput:
    record_type: str; schema_version: int
    path: Path; source_commit_oid: str; source_tree_oid: str
    binding_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class AdapterConfigInput:
    record_type: str; schema_version: int
    adapter_kind: str; command_argv: tuple[str, ...]
    environment: tuple[AdapterEnvironmentEntry, ...]
    timeout_seconds: int; working_directory: Path; self_digest: str

@dataclass(frozen=True, slots=True)
class ScreenScheduleInput:
    record_type: str; schema_version: int
    schedule_digest: str; slots: tuple[str, ...]; slot_count: int; self_digest: str

@dataclass(frozen=True, slots=True)
class Task13CanaryResultInput:
    record_type: str; schema_version: int
    action_id: str; result_raw_sha256: str; authority_head: str
    canary_ledger_head: str; screen_ledger_head: str
    canary_receipt_raw_sha256: str; canary_counted_calls: int
    screen_counted_calls: int; generation_call_count: int; mandatory_stop: bool
    self_digest: str

@dataclass(frozen=True, slots=True)
class RiskAcceptanceInput:
    record_type: str; schema_version: int
    acceptance_id: str; authorization_phase: str; accepted_at_utc: str
    expires_at_utc: str; risk_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class RiskBindingsInput:
    record_type: str; schema_version: int
    source_commit_oid: str; source_tree_oid: str; authority_head: str
    canary_ledger_head: str; screen_ledger_head: str
    operator_digest: str; schedule_digest: str; self_digest: str

@dataclass(frozen=True, slots=True)
class Task14AdmissionInput:
    record_type: str; schema_version: int
    action_id: str; admission_raw_sha256: str; verification_time_utc: str
    authority_state_raw_sha256: str; canary_ledger_raw_sha256: str
    screen_ledger_raw_sha256: str; state_byte_equal: bool
    execution_effect_count: int; mandatory_stop: bool; self_digest: str

@dataclass(frozen=True, slots=True)
class DecisionContractInput:
    record_type: str; schema_version: int
    decision_contract_digest: str; replacement_rule: str
    replacement_cap_per_slot: int; attempt_cap_per_slot: int
    selected_slot_count: int; screen_call_cap: int; generation_call_cap: int
    self_digest: str

@dataclass(frozen=True, slots=True)
class EvidenceRootsInput:
    record_type: str; schema_version: int
    roots: tuple[EvidenceRootEntry, ...]; root_count: int; self_digest: str

@dataclass(frozen=True, slots=True)
class ScreenPrecloseAggregateInput:
    record_type: str; schema_version: int
    action_id: str; c10_admission_raw_sha256: str
    manifest_raw_sha256: str; review_raw_sha256: str; envelope_raw_sha256: str
    execution_binding_digest: str; terminal_raw_sha256: str
    journal_head_raw_sha256: str; source_commit_oid: str; source_tree_oid: str
    cli_git_blob_oid: str; cli_raw_sha256: str; helper_git_blob_oid: str
    helper_raw_sha256: str; schedule_digest: str; decision_contract_digest: str
    authority_head_before: str; authority_head_open_h2: str
    screen_ledger_head_before: str; screen_ledger_head_open_h2: str
    selected_slot_count: int; attempt_record_count: int
    selected_slots: tuple[SelectedSlot, ...]; counted_screen_calls: int
    generation_call_count: int; phase_status: str; checkpoint: str
    absence_proofs: AbsenceProofs; close_call_count: int
    effect_counters: tuple[EffectCounterEntry, ...]; mandatory_stop: bool
    self_digest: str

@dataclass(frozen=True, slots=True)
class ScreenPrecloseReviewInput:
    record_type: str; schema_version: int
    review_id: str; aggregate_path: Path; aggregate_raw_sha256: str
    aggregate_self_digest: str; source_commit_oid: str; source_tree_oid: str
    cli_raw_sha256: str; helper_raw_sha256: str; authority_head_open_h2: str
    screen_ledger_head_open_h2: str; selected_slot_count: int
    attempt_record_count: int; counted_screen_calls: int
    generation_call_count: int; spec_verdict: str; quality_verdict: str
    security_verdict: str; critical_findings: int; high_findings: int
    medium_findings: int; decision: str; reviewer_identity_digest: str
    issued_at_utc: str; self_digest: str

ParsedInputValue: TypeAlias = (
    Task12ReleaseInput | AuthorityStateInput | LedgerStateInput |
    AuthorizationPacketInput | ValidationContextInput | VerificationTimeInput |
    CanarySlotInput | EvidenceRootInput | AdapterConfigInput | ScreenScheduleInput |
    Task13CanaryResultInput | RiskAcceptanceInput | RiskBindingsInput |
    Task14AdmissionInput | DecisionContractInput | EvidenceRootsInput |
    ScreenPrecloseAggregateInput | ScreenPrecloseReviewInput
)

@dataclass(frozen=True, slots=True)
class VerifiedOperatorInput:
    role: str
    path: Path
    raw_bytes: bytes
    raw_sha256: str
    parsed: ParsedInputValue
```

For every `ROLE_SCHEMA` row, `dataclasses.fields(parsed)` must equal that row's exact field tuple byte-for-byte, including `record_type`, `schema_version`, and trailing `self_digest`; the parser checks this invariant before returning. `parse_operator_input_value` rejects duplicate keys and noncanonical bytes, requires the role's exact record type/field tuple, exact built-in scalar types, exact nested tuple types, and only the role-local invariants below, then constructs the named frozen type. It verifies `expected_raw_sha256` before JSON parsing and never exposes the intermediate dict. It cannot inspect a manifest or sibling record and therefore never claims a source/target/schedule/head/sibling relation.

```python
ROLE_LOCAL_INVARIANTS = {
    "task12_release": ("canary_counted_calls==0", "screen_counted_calls==0", "generation_call_count==0"),
    "authority_state_before": ("heads_are_sha256",),
    "canary_ledger_before": ("authorization_phase==canary", "slot_cap==1", "counts_nonnegative"),
    "screen_ledger_before": ("authorization_phase==screen", "slot_cap==40", "counts_nonnegative"),
    "authorization_packet": ("closed_nonempty_policy_and_route_digests",),
    "validation_context": ("source_root_is_absolute_nonsymlink_path",),
    "verification_time": ("value_utc_is_exact_Z_seconds",),
    "canary_slot": ("attempt_ordinal==1",),
    "evidence_root": ("absolute_nonsymlink_path",),
    "adapter_config": ("argv_and_environment_are_closed_tuples",),
    "screen_schedule": ("slot_count==len(slots)", "slots_unique_in_order"),
    "task13_canary_result": ("counts_are_1_0_1", "mandatory_stop_is_true"),
    "operator_risk_acceptance": ("authorization_phase==screen", "time_window_is_canonical"),
    "operator_risk_bindings": ("all_heads_are_sha256",),
    "task14_admission": ("state_byte_equal_is_true", "execution_effect_count==0", "mandatory_stop_is_true"),
    "decision_contract": ("replacement_caps_are_1_2", "counts_are_40_40_41"),
    "evidence_roots": ("root_count==len(roots)", "slot_ids_unique"),
    "screen_preclose_aggregate": (
        "selected_slots_exact_40", "calls_are_40_41", "state_is_open_H2",
        "selected_slot_null_pairs_valid", "close_call_count==0",
        "mandatory_stop_is_true", "effect_counters_are_closed",
    ),
    "screen_preclose_review": ("verdicts_PASS", "findings_0_0_0", "decision_authorize_close_review_only"),
}

OPERATION_INPUT_ROLES = {
    "c9-canary": (
        "task12_release", "authority_state_before", "canary_ledger_before",
        "screen_ledger_before", "authorization_packet", "validation_context",
        "verification_time", "canary_slot", "evidence_root", "adapter_config",
        "screen_schedule",
    ),
    "c10-screen-admission": (
        "task13_canary_result", "authority_state_before", "canary_ledger_before",
        "screen_ledger_before", "operator_risk_acceptance",
        "operator_risk_bindings", "verification_time",
    ),
    "c11-screen-preclose": (
        "task14_admission", "authority_state_before", "canary_ledger_before",
        "screen_ledger_before", "authorization_packet", "validation_context",
        "verification_time", "screen_schedule", "decision_contract",
        "evidence_roots", "adapter_config",
    ),
    "c11-screen-close": (
        "screen_preclose_aggregate", "screen_preclose_review",
        "authority_state_before", "screen_ledger_before",
    ),
}

CROSS_RECORD_INVARIANTS = {
    "all": (
        ("manifest-operation", (("manifest", "operation"), ("operation", "value"))),
        ("manifest-input-refs", (
            ("manifest", "input_files"), ("inputs", "role"),
            ("inputs", "path"), ("inputs", "raw_sha256"),
        )),
        ("allowed-effects", (
            ("manifest", "allowed_effect_classes"), ("manifest", "effect_bindings"),
            ("operation", "value"), ("constant:OPERATION_ALLOWED_EFFECT_CLASSES", "value"),
            ("constant:AUTHORIZED_EFFECT_NULL_FIELDS", "value"),
        )),
        ("before-state-roles", (("manifest", "before_state_roles"), ("inputs", "role"))),
    ),
    "c9-canary": (
        ("source-identity", (
            ("manifest", "source_commit_oid"), ("manifest", "source_tree_oid"),
            ("manifest", "cli_raw_sha256"), ("manifest", "helper_raw_sha256"),
            ("task12_release", "source_commit_oid"), ("task12_release", "source_tree_oid"),
            ("task12_release", "cli_raw_sha256"), ("task12_release", "helper_raw_sha256"),
            ("authorization_packet", "source_commit_oid"), ("authorization_packet", "source_tree_oid"),
            ("validation_context", "source_commit_oid"), ("validation_context", "source_tree_oid"),
            ("evidence_root", "source_commit_oid"), ("evidence_root", "source_tree_oid"),
        )),
        ("runtime-identity", (("manifest", "runtime_closure_digest"), ("validation_context", "runtime_closure_digest"))),
        ("working-directory", (("manifest", "cwd"), ("adapter_config", "working_directory"))),
        ("target-generation", (("manifest", "target_identity"), ("authority_state_before", "generation"))),
        ("authority-head", (("authority_state_before", "authority_head"), ("task12_release", "authority_head"))),
        ("canary-ledger-state", (
            ("canary_ledger_before", "ledger_head"), ("canary_ledger_before", "counted_call_count"),
            ("canary_ledger_before", "generation_call_count"), ("task12_release", "canary_ledger_head"),
            ("task12_release", "canary_counted_calls"), ("task12_release", "generation_call_count"),
        )),
        ("screen-ledger-state", (
            ("screen_ledger_before", "ledger_head"), ("screen_ledger_before", "counted_call_count"),
            ("task12_release", "screen_ledger_head"), ("task12_release", "screen_counted_calls"),
        )),
        ("permit-null-context", (
            ("operation", "value"), ("authority_state_before", "canary_permit_digest"),
            ("authority_state_before", "screen_permit_digest"), ("canary_ledger_before", "permit_digest"),
            ("screen_ledger_before", "permit_digest"), ("authority_state_before", "canary_phase"),
            ("authority_state_before", "screen_phase"), ("canary_ledger_before", "phase_state"),
            ("screen_ledger_before", "phase_state"), ("constant:INPUT_NULL_FIELDS", "value"),
        )),
        ("authorization-schedule", (
            ("operation", "value"), ("authorization_packet", "authorization_phase"),
            ("authorization_packet", "generation"),
            ("authorization_packet", "schedule_digest"), ("authority_state_before", "generation"),
            ("canary_ledger_before", "schedule_digest"), ("screen_ledger_before", "schedule_digest"),
            ("screen_schedule", "schedule_digest"),
        )),
        ("canary-slot-schedule", (
            ("canary_slot", "slot_id"), ("canary_slot", "schedule_digest"),
            ("screen_schedule", "slots"), ("screen_schedule", "schedule_digest"),
        )),
    ),
    "c10-screen-admission": (
        ("source-identity", (
            ("manifest", "source_commit_oid"), ("manifest", "source_tree_oid"),
            ("operator_risk_bindings", "source_commit_oid"), ("operator_risk_bindings", "source_tree_oid"),
        )),
        ("target-generation", (("manifest", "target_identity"), ("authority_state_before", "generation"))),
        ("authority-heads", (
            ("authority_state_before", "authority_head"), ("task13_canary_result", "authority_head"),
            ("operator_risk_bindings", "authority_head"),
        )),
        ("canary-ledger-state", (
            ("canary_ledger_before", "ledger_head"), ("canary_ledger_before", "counted_call_count"),
            ("canary_ledger_before", "generation_call_count"), ("task13_canary_result", "canary_ledger_head"),
            ("task13_canary_result", "canary_counted_calls"), ("task13_canary_result", "generation_call_count"),
            ("operator_risk_bindings", "canary_ledger_head"),
        )),
        ("screen-ledger-state", (
            ("screen_ledger_before", "ledger_head"), ("screen_ledger_before", "counted_call_count"),
            ("screen_ledger_before", "generation_call_count"), ("screen_ledger_before", "schedule_digest"),
            ("task13_canary_result", "screen_ledger_head"), ("task13_canary_result", "screen_counted_calls"),
            ("task13_canary_result", "generation_call_count"),
            ("operator_risk_bindings", "screen_ledger_head"), ("operator_risk_bindings", "schedule_digest"),
        )),
        ("permit-null-context", (
            ("operation", "value"), ("authority_state_before", "canary_permit_digest"),
            ("authority_state_before", "screen_permit_digest"), ("canary_ledger_before", "permit_digest"),
            ("screen_ledger_before", "permit_digest"), ("authority_state_before", "canary_phase"),
            ("authority_state_before", "screen_phase"), ("canary_ledger_before", "phase_state"),
            ("screen_ledger_before", "phase_state"), ("constant:INPUT_NULL_FIELDS", "value"),
        )),
        ("risk-window", (
            ("verification_time", "value_utc"), ("operator_risk_acceptance", "accepted_at_utc"),
            ("operator_risk_acceptance", "expires_at_utc"),
        )),
    ),
    "c11-screen-preclose": (
        ("source-identity", (
            ("manifest", "source_commit_oid"), ("manifest", "source_tree_oid"),
            ("authorization_packet", "source_commit_oid"), ("authorization_packet", "source_tree_oid"),
            ("validation_context", "source_commit_oid"), ("validation_context", "source_tree_oid"),
        )),
        ("runtime-identity", (("manifest", "runtime_closure_digest"), ("validation_context", "runtime_closure_digest"))),
        ("working-directory", (("manifest", "cwd"), ("adapter_config", "working_directory"))),
        ("target-generation", (("manifest", "target_identity"), ("authority_state_before", "generation"))),
        ("admission-state-bytes", (
            ("task14_admission", "authority_state_raw_sha256"), ("authority_state_before", "state_raw_sha256"),
            ("task14_admission", "canary_ledger_raw_sha256"), ("canary_ledger_before", "ledger_raw_sha256"),
            ("task14_admission", "screen_ledger_raw_sha256"), ("screen_ledger_before", "ledger_raw_sha256"),
        )),
        ("authorization-schedule", (
            ("operation", "value"), ("authorization_packet", "authorization_phase"),
            ("authorization_packet", "generation"),
            ("authorization_packet", "schedule_digest"), ("authority_state_before", "generation"),
            ("canary_ledger_before", "schedule_digest"), ("screen_ledger_before", "schedule_digest"),
            ("screen_schedule", "schedule_digest"),
        )),
        ("schedule-decision-roots", (
            ("screen_schedule", "schedule_digest"), ("screen_schedule", "slots"),
            ("screen_schedule", "slot_count"), ("decision_contract", "selected_slot_count"),
            ("decision_contract", "screen_call_cap"), ("decision_contract", "generation_call_cap"),
            ("evidence_roots", "roots"), ("evidence_roots", "root_count"),
        )),
        ("permit-null-context", (
            ("operation", "value"), ("authority_state_before", "canary_permit_digest"),
            ("authority_state_before", "screen_permit_digest"), ("canary_ledger_before", "permit_digest"),
            ("screen_ledger_before", "permit_digest"), ("authority_state_before", "canary_phase"),
            ("authority_state_before", "screen_phase"), ("canary_ledger_before", "phase_state"),
            ("screen_ledger_before", "phase_state"), ("constant:INPUT_NULL_FIELDS", "value"),
        )),
    ),
    "c11-screen-close": (
        ("source-identity", (
            ("manifest", "source_commit_oid"), ("manifest", "source_tree_oid"),
            ("screen_preclose_aggregate", "source_commit_oid"), ("screen_preclose_aggregate", "source_tree_oid"),
            ("screen_preclose_review", "source_commit_oid"), ("screen_preclose_review", "source_tree_oid"),
            ("manifest", "cli_git_blob_oid"), ("manifest", "helper_git_blob_oid"),
            ("screen_preclose_aggregate", "cli_git_blob_oid"),
            ("screen_preclose_aggregate", "helper_git_blob_oid"),
            ("manifest", "cli_raw_sha256"), ("manifest", "helper_raw_sha256"),
            ("screen_preclose_aggregate", "cli_raw_sha256"), ("screen_preclose_aggregate", "helper_raw_sha256"),
            ("screen_preclose_review", "cli_raw_sha256"), ("screen_preclose_review", "helper_raw_sha256"),
        )),
        ("aggregate-review-identity", (
            ("input:screen_preclose_aggregate", "path"), ("input:screen_preclose_aggregate", "raw_sha256"),
            ("screen_preclose_aggregate", "self_digest"),
            ("screen_preclose_review", "aggregate_path"),
            ("screen_preclose_review", "aggregate_raw_sha256"), ("screen_preclose_review", "aggregate_self_digest"),
        )),
        ("target-generation", (("manifest", "target_identity"), ("authority_state_before", "generation"))),
        ("open-h2-heads", (
            ("screen_preclose_aggregate", "authority_head_open_h2"),
            ("screen_preclose_aggregate", "screen_ledger_head_open_h2"),
            ("screen_preclose_aggregate", "schedule_digest"),
            ("screen_preclose_review", "authority_head_open_h2"), ("screen_preclose_review", "screen_ledger_head_open_h2"),
            ("authority_state_before", "authority_head"), ("screen_ledger_before", "ledger_head"),
            ("screen_ledger_before", "schedule_digest"),
        )),
        ("aggregate-counts", (
            ("screen_preclose_aggregate", "selected_slot_count"), ("screen_preclose_aggregate", "selected_slots"),
            ("screen_preclose_aggregate", "attempt_record_count"),
            ("screen_preclose_aggregate", "counted_screen_calls"),
            ("screen_preclose_aggregate", "generation_call_count"),
            ("screen_preclose_review", "selected_slot_count"), ("screen_preclose_review", "attempt_record_count"),
            ("screen_preclose_review", "counted_screen_calls"), ("screen_preclose_review", "generation_call_count"),
        )),
        ("close-effect-successors", (
            ("manifest", "effect_bindings"), ("input:screen_preclose_aggregate", "raw_sha256"),
            ("screen_preclose_review", "aggregate_raw_sha256"), ("authority_state_before", "state_raw_sha256"),
            ("authority_state_before", "authority_head"), ("screen_ledger_before", "ledger_raw_sha256"),
            ("screen_ledger_before", "ledger_head"), ("constant:AUTHORIZED_EFFECT_NULL_FIELDS", "value"),
        )),
        ("permit-null-context", (
            ("operation", "value"), ("authority_state_before", "screen_permit_digest"),
            ("screen_ledger_before", "permit_digest"), ("authority_state_before", "screen_phase"),
            ("screen_ledger_before", "phase_state"), ("constant:INPUT_NULL_FIELDS", "value"),
        )),
    ),
}
```

Every invariant row is `(invariant_id, exact_field_refs)`; every ref is exactly `(manifest|inputs|operation|one ordered role|input:one ordered role|constant:NAME, exact_field)`, with no slash, wildcard or prose path. Import-time static validation resolves manifest fields against `OPERATOR_MANIFEST_FIELDS`, collective wrapper fields against `VERIFIED_OPERATOR_INPUT_FIELDS`, role fields against that role's exact `ROLE_SCHEMA` tuple, role-qualified `input:ROLE` fields against `VERIFIED_OPERATOR_INPUT_FIELDS`, `operation.value` against the function argument and constants against a fixed allowlist. It rejects an unknown source/field, a role absent from `OPERATION_INPUT_ROLES[operation]`, a duplicate invariant id, or a row with fewer than two visible refs. `validate_operator_input_set` first requires exact ordered roles, object-identity equality between each manifest `InputFileRef` and each verified role/path/raw digest, then dispatches only the literal invariant ids above. It returns the same tuple object on success and has no filesystem, JSON, Git, clock, journal or effect capability.

### CO package, journal, result, and capability types

The package core is deliberately head-free and cycle-free. It is built exactly once after all three outer records and every input have been verified. `package_raw_sha256` hashes the canonical bytes of this named core; neither the digest itself, a current Authority/ledger head, a terminal result, nor a journal digest is in the core.

```python
PACKAGE_HEAD_FREE_CORE_FIELDS = (
    "operation", "action_id", "manifest_raw_sha256", "review_raw_sha256",
    "envelope_raw_sha256", "execution_binding_digest", "input_role_digests",
    "result_root", "replay_identity",
)
INPUT_ROLE_DIGEST_FIELDS = ("role", "raw_sha256")
HEAD_SNAPSHOT_FIELDS = (
    "authority_raw_sha256", "authority_head", "canary_ledger_raw_sha256",
    "canary_ledger_head", "screen_ledger_raw_sha256", "screen_ledger_head",
    "canary_phase_state", "canary_checkpoint", "screen_phase_state",
    "screen_checkpoint",
)
EFFECT_RECORD_FIELDS = (
    "effect_index", "effect_class", "transition", "target_path",
    "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
    "invocation_started", "counted_call_delta",
)
EFFECT_RECORD_NULL_FIELDS = {
    "external-state-successor": (),
    "read-only-verification": (),
    "invocation-artifact": (
        "before_raw_sha256", "previous_head", "new_head",
    ),
    "result-journal-terminal-body": (
        "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
    ),
}
EFFECT_RECORD_CONTEXT_BY_CLASS = {
    "authority_transition": "external-state-successor",
    "canary_ledger_transition": "external-state-successor",
    "screen_ledger_transition": "external-state-successor",
    "authority_close_transition": "external-state-successor",
    "screen_ledger_open_h2_to_closed_transition": "external-state-successor",
    "read_only_verification": "read-only-verification",
    "canary_invocation": "invocation-artifact",
    "screen_invocation": "invocation-artifact",
    "result_journal_write": "result-journal-terminal-body",
}
FAILURE_FIELDS = (
    "failure_class", "failure_code", "message_digest", "mutation_window",
    "safe_to_observe_only",
)
RECOVERY_FIELDS = (
    "classification", "prior_action_id", "completed_prefix",
    "may_issue", "may_reserve", "may_invoke", "may_handoff", "may_close",
)
JOURNAL_EVENT_FIELDS = (
    "record_type", "schema_version", "sequence", "event_kind",
    "previous_event_raw_sha256", "package_raw_sha256", "before_heads",
    "after_heads", "effect", "failure", "recovery", "terminal_status",
    "self_digest",
)
CANARY_OUTCOME_FIELDS = (
    "canary_report_raw_sha256", "canary_receipt_raw_sha256",
    "counted_canary_calls", "handoff_completed",
)
ADMISSION_OUTCOME_FIELDS = (
    "verification_time_utc", "state_byte_equal", "execution_effect_count",
)
PRECLOSE_OUTCOME_FIELDS = (
    "aggregate_raw_sha256", "selected_slots", "attempt_record_count",
    "counted_screen_calls", "generation_call_count", "close_call_count",
)
CLOSE_OUTCOME_FIELDS = (
    "aggregate_raw_sha256", "aggregate_review_raw_sha256", "close_call_count",
    "screen_ledger_before_raw_sha256", "screen_ledger_after_raw_sha256",
)
OPERATOR_TERMINAL_FIELDS = (
    "record_type", "schema_version", "action_id", "operation", "status",
    "exit_code", "package_raw_sha256", "journal_head_raw_sha256",
    "before_heads", "after_heads", "completed_transitions", "effects",
    "invocation_started", "counted_canary_calls", "counted_screen_calls",
    "generation_call_count", "operation_result", "failure", "recovery",
    "mandatory_stop", "terminal_at_utc", "self_digest",
)
OPERATOR_STOP_FIELDS = OPERATOR_TERMINAL_FIELDS
VERIFIED_OPERATOR_INPUT_FIELDS = (
    "role", "path", "raw_bytes", "raw_sha256", "parsed",
)
OPERATOR_PACKAGE_FIELDS = (
    "operation", "action_id", "manifest_path", "manifest_raw_bytes",
    "manifest_raw_sha256", "manifest", "review_path", "review_raw_bytes",
    "review_raw_sha256", "review", "envelope_path", "envelope_raw_bytes",
    "envelope_raw_sha256", "envelope", "execution_binding_digest", "inputs",
    "package_core_raw_bytes", "package_raw_sha256", "result_root",
)
OPERATOR_TERMINAL_RESULT_FIELDS = (
    "operation", "action_id", "status", "exit_code", "terminal_path",
    "terminal_raw_bytes", "terminal_raw_sha256", "package_raw_sha256",
    "journal_head_raw_sha256", "before_heads", "after_heads",
    "completed_transitions", "effects", "invocation_started",
    "counted_canary_calls", "counted_screen_calls", "generation_call_count",
    "operation_result", "failure", "recovery", "mandatory_stop",
    "terminal_at_utc", "self_digest",
)
OPERATOR_STOP_RESULT_FIELDS = OPERATOR_TERMINAL_RESULT_FIELDS
CLOSE_DEPENDENCIES_FIELDS = (
    "read_current_heads", "validate_aggregate", "validate_aggregate_review",
    "close_execution_phase",
)
```

```python
@dataclass(frozen=True, slots=True)
class HeadSnapshot:
    authority_raw_sha256: str; authority_head: str
    canary_ledger_raw_sha256: str; canary_ledger_head: str
    screen_ledger_raw_sha256: str; screen_ledger_head: str
    canary_phase_state: str; canary_checkpoint: str
    screen_phase_state: str; screen_checkpoint: str

@dataclass(frozen=True, slots=True)
class EffectRecord:
    effect_index: int; effect_class: str; transition: str; target_path: Path
    before_raw_sha256: str | None; after_raw_sha256: str | None
    previous_head: str | None; new_head: str | None
    invocation_started: bool; counted_call_delta: int

@dataclass(frozen=True, slots=True)
class OperatorFailure:
    failure_class: str; failure_code: str; message_digest: str
    mutation_window: str; safe_to_observe_only: bool

@dataclass(frozen=True, slots=True)
class OperatorRecovery:
    classification: str; prior_action_id: str; completed_prefix: tuple[str, ...]
    may_issue: bool; may_reserve: bool; may_invoke: bool
    may_handoff: bool; may_close: bool

@dataclass(frozen=True, slots=True)
class JournalEvent:
    record_type: str; schema_version: int; sequence: int; event_kind: str
    previous_event_raw_sha256: str | None; package_raw_sha256: str
    before_heads: HeadSnapshot; after_heads: HeadSnapshot
    effect: EffectRecord | None; failure: OperatorFailure | None
    recovery: OperatorRecovery | None; terminal_status: str | None
    self_digest: str

@dataclass(frozen=True, slots=True)
class CanaryOutcome:
    canary_report_raw_sha256: str; canary_receipt_raw_sha256: str
    counted_canary_calls: int; handoff_completed: bool

@dataclass(frozen=True, slots=True)
class AdmissionOutcome:
    verification_time_utc: str; state_byte_equal: bool; execution_effect_count: int

@dataclass(frozen=True, slots=True)
class PrecloseOutcome:
    aggregate_raw_sha256: str; selected_slots: tuple[SelectedSlot, ...]
    attempt_record_count: int; counted_screen_calls: int
    generation_call_count: int; close_call_count: int

@dataclass(frozen=True, slots=True)
class CloseOutcome:
    aggregate_raw_sha256: str; aggregate_review_raw_sha256: str
    close_call_count: int; screen_ledger_before_raw_sha256: str
    screen_ledger_after_raw_sha256: str

OperationOutcome: TypeAlias = CanaryOutcome | AdmissionOutcome | PrecloseOutcome | CloseOutcome

@dataclass(frozen=True, slots=True)
class OperatorPackage:
    operation: str
    action_id: str
    manifest_path: Path
    manifest_raw_bytes: bytes
    manifest_raw_sha256: str
    manifest: ParsedOperatorManifest
    review_path: Path
    review_raw_bytes: bytes
    review_raw_sha256: str
    review: OperatorActionReview
    envelope_path: Path
    envelope_raw_bytes: bytes
    envelope_raw_sha256: str
    envelope: OperatorEnvelope
    execution_binding_digest: str
    inputs: tuple[VerifiedOperatorInput, ...]
    package_core_raw_bytes: bytes
    package_raw_sha256: str
    result_root: Path

@dataclass(frozen=True, slots=True)
class OperatorTerminalResult:
    operation: str; action_id: str; status: str; exit_code: int
    terminal_path: Path; terminal_raw_bytes: bytes; terminal_raw_sha256: str
    package_raw_sha256: str; journal_head_raw_sha256: str
    before_heads: HeadSnapshot; after_heads: HeadSnapshot
    completed_transitions: tuple[str, ...]; effects: tuple[EffectRecord, ...]
    invocation_started: bool; counted_canary_calls: int
    counted_screen_calls: int; generation_call_count: int
    operation_result: OperationOutcome; failure: None; recovery: None
    mandatory_stop: bool; terminal_at_utc: str; self_digest: str

@dataclass(frozen=True, slots=True)
class OperatorStopResult:
    operation: str; action_id: str; status: str; exit_code: int
    terminal_path: Path; terminal_raw_bytes: bytes; terminal_raw_sha256: str
    package_raw_sha256: str; journal_head_raw_sha256: str
    before_heads: HeadSnapshot; after_heads: HeadSnapshot
    completed_transitions: tuple[str, ...]; effects: tuple[EffectRecord, ...]
    invocation_started: bool; counted_canary_calls: int
    counted_screen_calls: int; generation_call_count: int
    operation_result: None; failure: OperatorFailure
    recovery: OperatorRecovery | None; mandatory_stop: bool
    terminal_at_utc: str; self_digest: str

OperatorExecutionResult: TypeAlias = OperatorTerminalResult | OperatorStopResult

@dataclass(frozen=True, slots=True)
class _CloseDependencies:
    read_current_heads: Callable[[], HeadSnapshot]
    validate_aggregate: Callable[[ScreenPrecloseAggregateInput], None]
    validate_aggregate_review: Callable[[ScreenPrecloseReviewInput], None]
    close_execution_phase: Callable[[HeadSnapshot], HeadSnapshot]
```

The implementation asserts `dataclasses.fields` against `VERIFIED_OPERATOR_INPUT_FIELDS`, `OPERATOR_PACKAGE_FIELDS`, `OPERATOR_TERMINAL_RESULT_FIELDS`, `OPERATOR_STOP_RESULT_FIELDS`, and `CLOSE_DEPENDENCIES_FIELDS` before the first package is accepted. The terminal-body parser retains every canonical `OPERATOR_TERMINAL_FIELDS` field in the frozen SUCCESS or STOP wrapper in addition to the actual terminal path/raw bytes/raw digest computed only after publication; SUCCESS requires `failure is recovery is None`, while STOP requires `operation_result is None` and the typed failure/recovery rules below. `EffectRecord.after_raw_sha256` is null only for a `result_journal_write` row embedded in the terminal body, where a non-null value would be the body's own future raw digest and is rejected; external successor effects remain fully byte/head bound.

The exact package-core construction is:

```python
def build_package_head_free_core(
    *,
    manifest_raw_sha256: str,
    review_raw_sha256: str,
    envelope_raw_sha256: str,
    manifest: ParsedOperatorManifest,
    inputs: tuple[VerifiedOperatorInput, ...],
) -> tuple[bytes, str]:
    value = {
        "operation": manifest.operation,
        "action_id": manifest.action_id,
        "manifest_raw_sha256": manifest_raw_sha256,
        "review_raw_sha256": review_raw_sha256,
        "envelope_raw_sha256": envelope_raw_sha256,
        "execution_binding_digest": execution_binding_digest(manifest),
        "input_role_digests": [
            {"role": item.role, "raw_sha256": item.raw_sha256} for item in inputs
        ],
        "result_root": str(manifest.result_root),
        "replay_identity": manifest.replay_identity,
    }
    assert tuple(value) == PACKAGE_HEAD_FREE_CORE_FIELDS
    raw = canonical_json_bytes(value)
    return raw, "sha256:" + hashlib.sha256(raw).hexdigest()
```

For close, the construction dependency graph and forbidden preimage keys are literal and import-time checked:

```python
CLOSE_CONSTRUCTION_EDGES = (
    ("manifest", "package-core"),
    ("package-core", "journal-and-external-outcomes"),
    ("journal-and-external-outcomes", "terminal-body"),
    ("terminal-body", "wrapper-and-handoff-digest"),
)
CLOSE_PREIMAGE_FORBIDDEN_KEYS = (
    "terminal_raw_sha256", "terminal_self_digest",
    "journal_head_raw_sha256", "package_raw_sha256",
)

def assert_close_construction_dag() -> None:
    nodes = {name for edge in CLOSE_CONSTRUCTION_EDGES for name in edge}
    incoming = {name: 0 for name in nodes}
    children = {name: [] for name in nodes}
    for before, after in CLOSE_CONSTRUCTION_EDGES:
        children[before].append(after)
        incoming[after] += 1
    ready = sorted(name for name, count in incoming.items() if count == 0)
    visited = []
    while ready:
        node = ready.pop(0)
        visited.append(node)
        for child in children[node]:
            incoming[child] -= 1
            if incoming[child] == 0:
                ready.append(child)
                ready.sort()
    if len(visited) != len(nodes):
        raise OperatorError("close construction graph has a back edge")

assert_close_construction_dag()
```

The close-manifest parser recursively rejects every `CLOSE_PREIMAGE_FORBIDDEN_KEYS` key in the manifest value and package-core value, requires row three `after_raw_sha256 is None`, and rejects a digest-shaped surrogate in any journal-target/decision field. Rows one and two are the only inputs to external successor derivation. After their actual bytes/heads and the final preceding journal head exist, the implementation builds the canonical SUCCESS/STOP terminal body with all three effect rows; its `result_journal_write` `EffectRecord` binds the reviewed target/transition and has both raw digests and both heads null. It serializes that body once, publishes through no-replace/full-write/fsync/reread, and only then computes the wrapper's `terminal_raw_sha256` from those reread bytes. That wrapper-only digest is never serialized into the body or journal row; final validation and handoff compare it with a fresh hash of the published bytes.

Static and runtime negative tests independently inject a terminal digest into the manifest and row-three binding, inject a self-referential digest into the terminal-body effect, alter the wrapper's final recomputation, and remove, add or reorder each of the three effect classes. Each mutation must reject while the close-only capability spy proves no extra Authority, Screen-ledger, journal or execution effect.

Journal event kinds are exact and append-only:

```python
JOURNAL_EVENT_KINDS = (
    "package-validated", "before-state", "effect-started", "effect-committed",
    "invocation-started", "aggregate-validated", "review-validated",
    "success", "stop",
)
JOURNAL_EVENT_NULL_FIELDS = {
    ("package-validated", "action"): (
        "previous_event_raw_sha256", "effect", "failure", "recovery", "terminal_status",
    ),
    ("before-state", "action"): ("effect", "failure", "recovery", "terminal_status"),
    ("effect-started", "action"): ("failure", "recovery", "terminal_status"),
    ("effect-committed", "action"): ("failure", "recovery", "terminal_status"),
    ("invocation-started", "action"): ("failure", "recovery", "terminal_status"),
    ("aggregate-validated", "action"): ("effect", "failure", "recovery", "terminal_status"),
    ("review-validated", "action"): ("effect", "failure", "recovery", "terminal_status"),
    ("success", "action"): ("effect", "failure", "recovery"),
    ("stop", "action"): ("effect", "recovery"),
    ("stop", "recovery-observation"): ("previous_event_raw_sha256", "effect"),
}
```

`sequence` starts at exact integer zero, advances by one, and determines filename `NNNNNNNN-event-kind.json`; action event zero is exactly `package-validated`, while a recovery-observation journal is the single sequence-zero `stop`, so and only so the applicable matrix row names `previous_event_raw_sha256`; every later event has the actual prior raw digest. Every event has the same non-null `package_raw_sha256`, `before_heads`, `after_heads`, and `self_digest`. For the applicable `(event_kind, action-or-recovery-observation)` key, exactly the named nullable fields are null and every other nullable field is non-null. Recovery is therefore non-null only for a separately reviewed observation STOP and all five capability booleans are false. SUCCESS has status `success`, exit 0, and a typed operation outcome matching the operation. STOP has a typed failure, status `stop`, exit 20, and no operation outcome. A path/type/null/order mismatch rejects the full chain.

`append_journal_event(*, journal: OperatorJournal, event: JournalEvent) -> bytes` first validates the exact field/null matrix and current sequence/previous digest, serializes canonical bytes, and publishes through `openat(O_CREAT|O_EXCL|O_NOFOLLOW, 0o600)`, full-write-with-`EINTR` retry, file fsync, descriptor reread equality, close, and events-directory fsync. `validate_operator_journal(*, package: OperatorPackage) -> tuple[JournalEvent, ...]` lists no other filename, requires contiguous monotonic sequence, recomputes every raw/self/previous/package digest and before→after head chain, and permits exactly one final `success` or `stop`. Terminal publication uses the same no-replace/fsync/reread sequence at result-root level, then fsyncs the root and reruns `validate_operator_journal`; a partial, duplicate, overwritten, reordered, unfsynced, foreign-package, or post-terminal event is rejection.

The helper exposes exactly these public/internal signatures:

```text
parse_operator_utc(value: object) -> datetime
parse_operator_manifest(*, raw: bytes) -> ParsedOperatorManifest
parse_operator_action_review(*, raw: bytes) -> OperatorActionReview
parse_operator_envelope(*, raw: bytes) -> OperatorEnvelope
parse_operator_input_value(*, role: str, raw: bytes, expected_raw_sha256: str) -> VerifiedOperatorInput
validate_operator_input_set(*, operation: str, manifest: ParsedOperatorManifest, inputs: tuple[VerifiedOperatorInput, ...]) -> tuple[VerifiedOperatorInput, ...]
load_operator_execution_package(*, operation: str, envelope_path: Path, result_root: Path) -> OperatorPackage
run_operator_from_envelope(*, operation: str, envelope_path: Path, result_root: Path) -> OperatorExecutionResult
run_c9_canary(*, package: OperatorPackage, dependencies: _E4OperatorDependencies) -> OperatorExecutionResult
run_c10_screen_admission(*, package: OperatorPackage, dependencies: _E4OperatorDependencies) -> OperatorExecutionResult
run_c11_screen_preclose(*, package: OperatorPackage, dependencies: _E4OperatorDependencies) -> OperatorExecutionResult
run_c11_screen_close(*, package: OperatorPackage, dependencies: _CloseDependencies) -> OperatorExecutionResult
classify_operator_recovery(*, package: OperatorPackage, journal_events: tuple[JournalEvent, ...], current_heads: HeadSnapshot) -> OperatorRecovery
validate_operator_terminal_result(*, raw: bytes, expected_operation: str, expected_action_id: str) -> OperatorTerminalResult | OperatorStopResult
```

SUCCESS exits 0. A durable STOP exits 20. Grammar errors exit 2. A package rejection before a safe private journal can be opened exits 64 and performs no effect. After journal creation, every caught failure writes STOP before returning; SUCCESS and STOP are mutually exclusive no-replace names.

Task 2's 18-method RED/GREEN contract expands each named method into subtests over every exact top-level and nested schema tuple. It constructs one valid instance of all nineteen `ROLE_SCHEMA` roles and one complete valid package for each of the four operations, plus valid instances of `InputFileRef`, every operation/index/class `AuthorizedEffectBinding`, `JournalContract`, `RecoveryRef`, `ParsedOperatorManifest`, `OperatorActionReview`, `OperatorEnvelope`, `SELECTED_SLOT_FIELDS`, `EFFECT_COUNTER_ENTRY_FIELDS`, `ABSENCE_PROOF_FIELDS`, `VerifiedOperatorInput`, `HeadSnapshot`, `EffectRecord`, `OperatorFailure`, `OperatorRecovery`, every journal-kind/context row, all four operation outcomes, `OperatorPackage`, `OperatorTerminalResult`, `OperatorStopResult`, and `_CloseDependencies`. It independently mutates every manifest/input/effect/journal field-qualified null case, each `slot_cap` by wrong exact int/type/value, every `ROLE_LOCAL_INVARIANTS` relation, and every field-pair row in `CROSS_RECORD_INVARIANTS`; each invalid package fails before result-root/journal creation and every effect spy remains zero. Import-time static tests resolve every cross row and prove both referenced field sets are visible to the exact `operation/manifest/inputs` arguments. The four valid fake runs assert `package.manifest is observed_manifest`, `package.inputs is observed_inputs`, `validate_operator_input_set(...) is observed_inputs`, every `VerifiedOperatorInput.raw_bytes` is the exact one-read object paired with its typed `parsed`, and no operation calls JSON parsing or reopens an input. The RED must fail all these subtests before implementation; identical GREEN must pass all of them.

The exact UTC implementation is:

```python
from datetime import datetime, timezone
import re

def parse_operator_utc(value: object) -> datetime:
    if type(value) is not str or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value) is None:
        raise OperatorError("operator UTC timestamp is noncanonical")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise OperatorError("operator UTC timestamp is invalid") from error
    if type(parsed) is not datetime or parsed.tzinfo is not timezone.utc or parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise OperatorError("operator UTC timestamp is invalid")
    return parsed
```

The journal creates an exact 0700 result root and `events/` directory through held descriptors. Event names are monotonically numbered from `00000000`; every event contains sequence, previous-event raw digest, package digest, before/after heads, completed transition, effect class, invocation-start/count facts, and typed failure/recovery data. Each event uses `openat(O_CREAT|O_EXCL|O_NOFOLLOW,0600)`, full-write retry on `EINTR`, file fsync, reread/byte validation, and directory fsync. Terminal publication uses the same protocol and then rereads the entire chain. No file is replaced, truncated, unlinked, or silently accepted after a partial write.

Mutation windows are classified mechanically:

| operation | mutation windows | recovery result |
|---|---|---|
| C9 | permit issue; first reserve; Canary invocation start/commit; Canary close; handoff | current Authority/ledger/journal facts classify exact completed prefix; invocation never repeats; terminal STOP |
| C10 | none outside result root | any Authority/ledger byte drift is validation failure; terminal STOP |
| preclose | Screen open; permit issue; first/later/replacement reserve; invocation start/commit for each attempt | current facts classify each exact slot/attempt prefix; no implicit next attempt; terminal STOP |
| close | one close transition | unchanged open H2 means no close; exact closed state means record observed completion; ambiguous state STOP; never call close twice |

Abrupt death is not claimed to write in-process evidence. A new separately authorized recovery package names `recovery_of`; the dispatcher reads the prior no-replace journal plus Authority/worker-lease/execution-ledger facts, writes a deterministic STOP in the new result root, and cannot issue, reserve, invoke, hand off, or close.

The private test seam is a sealed exact `_TestE4OperatorDependencies` type constructed only inside `e4_operator.py`. `_run_operator_from_envelope_for_test(*, operation: str, envelope_path: Path, result_root: Path, dependencies: _TestE4OperatorDependencies, allow_test_seam: object) -> OperatorExecutionResult` requires `type(dependencies) is _TestE4OperatorDependencies` and `allow_test_seam is True`. The public CLI has no path to this name, type, flag, environment switch, import string, or callback.

---
### Task 1: CS — Close the Real e4 Screen Execution Interface Locally

**Files:**

- Create: `tools/ghb_phase1b/tests/test_e4_screen_execution.py`
- Modify production: `tools/ghb_phase1b/adapter.py`
- Modify production: `tools/ghb_phase1b/coordinator.py`
- Modify production: `tools/ghb_phase1b/g10_wiring.py`
- Modify production: `tools/ghb_phase1b/transport_canary.py`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: one `A 100644` test plus seven `M 100644` paths; no other tracked path
- Forbidden: `authority_deployment_cli.py`, `e4_operator.py`, all tracked artifacts/generators, starter-pack, benchmark, network, real Authority/socket, provider/model, Canary, Screen, host/Home, sudo, deletion

**Interfaces:**

- Consumes: C0N handoff `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/c0n-plan-review/R0/handoff.json` with exact values `C0N_PLAN_COMMIT`, `C0N_PLAN_TREE`, `C0N_PLAN_BLOB_OID`, `C0N_PLAN_RAW_SHA256`.
- Consumes: existing exact types `CommandAdapter`, `E4PhasePermit`, `EgressAttemptBindingV3`, `TrialEvidenceRoot`, `AgentRequest`, `AgentRun`, `CandidateTrialProjection`, and `TrialEvaluation`.
- Produces: `run_e4_screen_attempt_candidate_v1(*, adapter: CommandAdapter, phase_permit: E4PhasePermit, authorization_packet: Mapping[str, object], validation_context: Mapping[str, object], verification_time_utc: str, lock_root: Path, ledger_root: Path, evidence_root: TrialEvidenceRoot, source_root: Path) -> E4ScreenAttemptResult`.
- Produces: `recover_e4_screen_attempt_evidence_v1(*, ledger_root: Path, evidence_root: TrialEvidenceRoot, source_root: Path) -> E4ScreenAttemptResult`.
- Produces handoff values: `CS_REVIEWED_COMMIT`, `CS_REVIEWED_TREE`, `CS_ADAPTER_BLOB_OID`, `CS_ADAPTER_RAW_SHA256`, `CS_COORDINATOR_BLOB_OID`, `CS_COORDINATOR_RAW_SHA256`, `CS_G10_BLOB_OID`, `CS_G10_RAW_SHA256`, `CS_TRANSPORT_BLOB_OID`, `CS_TRANSPORT_RAW_SHA256`, `CS_TEST_FQN_LIST_SHA256`, `CS_FULL_FQN_COUNT`, `CS_FULL_FQN_LIST_SHA256`, `CS_FULL_SKIP_FQN_LIST_SHA256`, `ROOT3_DIGEST`.

- [ ] **Step 1: Validate C0N and freeze the pre-CS baseline**

Install the exact common helper and binder, verify the helper's frozen raw digest, and run `bind_reviewed_handoff C0N .superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/c0n-plan-review/R0/handoff.json`. Require `git rev-parse HEAD` equals `C0N_PLAN_COMMIT`, its tree equals `C0N_PLAN_TREE`, branch is `main`, and `git status --porcelain=v1 --untracked-files=no` is empty. This step cannot return values unless the actual R1 packet and result validate with `--require-result`.

Enumerate the current full suite without executing test bodies:

```bash
evidence=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-01-cs/R0
mkdir -p "$evidence/raw"
python3 - "$evidence/pre-cs-fqns.txt" <<'PY'
from pathlib import Path
import unittest, sys

def leaves(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from leaves(item)
        else:
            yield item

suite = unittest.defaultTestLoader.discover(
    "tools/ghb_phase1b/tests", pattern="test_*.py", top_level_dir="."
)
fqns = sorted(test.id() for test in leaves(suite))
assert fqns and len(fqns) == len(set(fqns))
Path(sys.argv[1]).write_bytes("".join(name + "\n" for name in fqns).encode("utf-8"))
print(f"fqns={len(fqns)}")
PY
```

Run this exact pre-CS list with `python3 -m unittest -v` by reading each line into a Bash array. Save raw output and exit. Parse exactly one `Ran` line; require count equals the number of list lines, exact stale Task9 FAIL/ERROR FQN sets from the reviewed C0N predecessor, and no import/fixture/environment failure. Extract every verbose `(skipped='reason')` FQN in order into `pre-cs-skips.txt`. Hash both raw lists. This baseline is derived at Task 1 and frozen in the CS packet; it is not a historical expected count.

- [ ] **Step 2: Write the exact tests-only RED**

Create one class `E4ScreenExecutionTests` with these exact methods in this order:

```python
CS_TEST_METHODS = (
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

Methods 1, 2, 5, 6, 7, 8, and 9 load future callables through:

```python
def _required_callable(test: unittest.TestCase, module: object, name: str):
    value = getattr(module, name, None)
    test.assertTrue(callable(value), f"required callable missing: {name}")
    return value
```

Method 3 requires phase-neutral Screen support and is the eighth failing witness. Method 4 and method 10 are already-green controls. Method 4 uses this exact ordered mutation matrix and spies on `CommandAdapter._run_core`, `execution_ledger.mark_invocation_started`, and `adapter.subprocess.Popen`; every row requires all three counts zero:

| mutation | subTest id | exact assertion message |
|---|---|---|
| phase | `binding=phase` | `forged phase rejected before effects` |
| ordinal | `binding=ordinal` | `forged ordinal rejected before effects` |
| call index | `binding=call_index` | `forged call index rejected before effects` |
| source | `binding=source` | `forged source rejected before effects` |
| schedule | `binding=schedule` | `forged schedule rejected before effects` |
| evidence root | `binding=evidence_root` | `forged evidence root rejected before effects` |
| ledger digest | `binding=ledger_digest` | `forged ledger digest rejected before effects` |
| route digest | `binding=route_digest` | `forged route digest rejected before effects` |
| permit | `binding=permit` | `forged permit rejected before effects` |
| callback | `binding=callback` | `callback input rejected before effects` |

Build a private `_screen_fixture` by reproducing the production canonical packet/permit/ledger schemas in this test file. It uses phase `screen`, prior Generation count 1, the tracked ordered 40-slot schedule, trial id `screen-{attempt_ordinal:02d}-{task_id}-{arm}`, and evidence `call_index == attempt_ordinal`. It imports no helper from another test module. Positive paths instantiate exact `CommandAdapter`, patch only its `_run_e4_authorized` method, and persist a genuine fake V3 guard receipt; `_run_core`, Popen, socket, provider, and model are forbidden.

Method 5 inspects the exact candidate signature and rejects these names:

```python
FORBIDDEN_CANDIDATE_PARAMETERS = {
    "authorization_phase", "slot_id", "task_id", "arm", "repeat", "call_index",
    "attempt_ordinal", "schedule_digest", "decision_contract", "prompt",
    "projection_factory", "evaluation_factory", "parser", "verifier",
    "receipt_digest",
}
```

Before RED, require the only changed path is the new test and that production, root3, tracked artifacts, generators, starter-pack, and benchmark are byte-equal to `C0N_PLAN_COMMIT`.

- [ ] **Step 3: Run and parse the exact RED**

Run these exact ten FQNs:

```bash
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
python3 -m unittest -v "${cs_fqns[@]}" >"$evidence/raw/red.log" 2>&1
red_exit=$?
set -e
printf '%s\n' "$red_exit" >"$evidence/raw/red.exit"
python3 - "$evidence/raw/red.log" "$evidence/raw/red.exit" "${cs_fqns[@]}" <<'PY'
from collections import Counter
from pathlib import Path
import re, sys
log, exit_path, *fqns = sys.argv[1:]
text = Path(log).read_text(encoding="utf-8")
assert Path(exit_path).read_text(encoding="ascii").strip() == "1"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["10"]
assert re.findall(r"^FAILED \(.+\)$", text, re.MULTILINE) == ["FAILED (failures=8)"]
headers = re.findall(r"^(FAIL|ERROR): [^(]+ \(([^)]+)\)$", text, re.MULTILINE)
expected = [fqns[index] for index in (0, 1, 2, 4, 5, 6, 7, 8)]
assert Counter(headers) == Counter(("FAIL", fqn) for fqn in expected)
assert not re.search(r"^ERROR: ", text, re.MULTILINE)
for token in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
    assert token not in text
print("CS RED exact 10 / 8F / 0E")
PY
```

Expected: parser exit 0 after observing test exit 1, exact eight named FAILs, no ERROR or skip, and production bytes still untouched.

- [ ] **Step 4: Implement fixed G10 values and phase-neutral V3 validation**

Add these exact value-returning signatures to `g10_wiring.py`:

```text
project_e4_screen_trial_from_source(*, source_root: Path, source_commit: str, task_id: str, arm: str) -> CandidateTrialProjection
evaluate_e4_screen_trial_from_source(*, source_root: Path, source_commit: str, task_id: str, arm: str, request: AgentRequest, result: AgentRun, trial_root: Path) -> TrialEvaluation
```

Both derive benchmark root only as `source_root / "experiments" / "generic-harness-benchmark"`, bind it through `_bind_runner_import_root`, require `git -C source_root rev-parse HEAD == source_commit`, reject source/benchmark dirt, revalidate held runner/shared directory identities on every call, and directly return the current projection/evaluation value. They never return a closure or accept a root/task/arm from the live candidate.

In `transport_canary.py`, add frozen slots `E4AttemptRuntimeBindingV3` with exact fields:

```python
E4_ATTEMPT_RUNTIME_FIELDS = (
    "authorization_phase", "ledger_attempt_ordinal", "slot_id", "call_index",
    "source_commit", "stage_d_source_digest", "schedule_digest",
    "ledger_header_digest", "reserved_ledger_digest", "evidence_root_digest",
    "route_digest", "permit_digest",
)
```

Add `_validate_e4_attempt_runtime_v3(*, request: AgentRequest, phase_permit: E4PhasePermit, ledger_root: Path, auth_route_contract: Mapping[str, object]) -> E4AttemptRuntimeBindingV3`. It reads phase only from the sealed permit, permits exact `canary` or `screen`, loads only that phase ledger, selects `binding.ledger_attempt_ordinal`, and checks phase/ordinal/slot/call/source/schedule/evidence/ledger/route/permit before any invocation marker. Canary additionally requires ordinal and call index 1; Screen requires call index equal ordinal. `CommandAdapter._run_e4_authorized` consumes only this returned exact type and never scans another ledger.

- [ ] **Step 5: Implement one Screen attempt, closed artifacts, and non-invoking recovery**

Add final frozen slots `E4ScreenAttemptResult` with this exact field order:

```python
SCREEN_RESULT_FIELDS = (
    "experiment_generation", "authorization_id", "authorization_phase",
    "manifest_digest", "source_commit", "stage_d_source_digest",
    "schedule_digest", "decision_contract_digest", "slot_id", "task_id", "arm",
    "repeat", "call_index", "ledger_attempt_ordinal", "replacement_of",
    "prompt_digest", "egress_receipt_digest", "reserved_ledger_digest",
    "committed_ledger_digest", "episode_judgment", "eligible",
    "invocation_started", "model_call_count", "failure_stage", "failure_code",
    "failure_retryable", "core_receipt_digest", "report_digest",
    "receipt_digest", "core_receipt_path", "report_path", "receipt_path",
)
```

The three canonical records use exact fields:

```python
SCREEN_CORE_FIELDS = (
    "record_type", "schema_version", "experiment_generation", "authorization_id",
    "authorization_phase", "manifest_digest", "source_commit",
    "stage_d_source_digest", "schedule_digest", "decision_contract_digest",
    "slot_id", "task_id", "arm", "repeat", "call_index",
    "ledger_attempt_ordinal", "replacement_of", "trial_id", "request_digest",
    "prompt_digest", "invocation_started", "model_call_count", "return_code",
    "timed_out", "failure_domain", "stdout_raw_sha256", "stderr_raw_sha256",
    "egress_receipt_digest", "pre_popen_proof_digest", "episode_judgment",
    "eligible", "failure_stage", "failure_code", "failure_retryable",
    "reserved_ledger_digest", "self_digest",
)
SCREEN_REPORT_FIELDS = (
    "record_type", "schema_version", "core_receipt_digest", "source_commit",
    "stage_d_source_digest", "schedule_digest", "decision_contract_digest",
    "slot_id", "ledger_attempt_ordinal", "replacement_of", "call_index",
    "prompt_digest", "egress_receipt_digest", "committed_ledger_digest",
    "episode_judgment", "eligible", "invocation_started", "model_call_count",
    "failure_stage", "failure_code", "failure_retryable", "self_digest",
)
SCREEN_RECEIPT_FIELDS = (
    "record_type", "schema_version", "report_digest", "report_raw_sha256",
    "core_receipt_digest", "egress_receipt_digest", "pre_popen_proof_digest",
    "committed_ledger_digest", "episode_judgment", "eligible",
    "invocation_started", "model_call_count", "failure_stage", "failure_code",
    "failure_retryable", "self_digest",
)
```

The candidate loads only the fixed tracked schedule, finds the reserved slot, derives trial id, calls the two fixed G10 values, creates one workspace, invokes `_run_e4_authorized` at most once, validates the genuine V3 or pre-Popen proof, writes bounded stdout/stderr and head-free core with descriptor-relative no-replace/fsync/reread validation, commits the same attempt using the raw core digest, then writes report and receipt. Transport success and benchmark judgment remain separate. No loop, allocation, or replacement exists in the candidate.

Recovery accepts no adapter or permit. It requires a matching committed Screen attempt and immutable core/raw artifacts, then writes only missing report/receipt bytes or accepts byte-identical existing bytes. A reserved or started attempt is owned by existing worker-lease orphan recovery; this callable never invokes, reserves, or changes counts.

- [ ] **Step 6: Run identical GREEN, regression, compile, static, and effect gates**

Run the same `cs_fqns` command and parser with exit 0, `Ran 10`, terminal `OK`, no headers or skips. Run affected modules `test_adapter`, `test_coordinator`, `test_g10_wiring`, `test_transport_canary`, and `test_e4_screen_execution` with a parser that derives its expected count from a freshly enumerated ordered FQN list. Run security modules `test_authority_deployment`, `test_completion_authority_service`, `test_execution_ledger`, and `test_e4_phase_security_mutations` the same way.

Re-enumerate full FQNs after the candidate. Require the sorted list equals `pre-cs-fqns.txt` plus exactly the ten `cs_fqns`, and hash it. Run the entire list once; require only the exact predecessor stale Task9 FAIL/ERROR FQNs, require the skip FQN list byte-equals `pre-cs-skips.txt`, and reject import/fixture/environment failures.

Compile the four production modules with `compile(path.read_bytes(), str(path), "exec")`. Static inspection requires the exact signatures/field tuples, one candidate adapter call site, zero loops in the candidate/recovery AST, no callback/import-string/eval, and unchanged public `run_screen`. Instrument the ten named tests so `_run_core`, Popen, socket connect, real Authority, provider/model, Canary, Screen, network, push, host/Home, sudo, and deletion counters are all integer zero.

- [ ] **Step 7a: Update root state and run the exact-eight candidate gates**

Update root3 via `apply_patch`. Run strict traceability, review authorization, reviewer assessment, active migration, full root-state self-check, root byte caps, exact-eight raw diff parser, protected-zero, `git diff --check`, compile, and clean-index checks.

- [ ] **Step 7b: Commit exact eight**

Commit exactly:

```bash
git add -- \
  tools/ghb_phase1b/adapter.py \
  tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/g10_wiring.py \
  tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/tests/test_e4_screen_execution.py \
  task_plan.md findings.md progress.md
git commit -m "feat(stage-d): close e4 screen execution"
```

Require sole parent `C0N_PLAN_COMMIT`, exact subject, exact-eight paths/status/modes, and clean tracked/index state.

- [ ] **Step 7c: Freeze and validate the CS R0 packet**

Freeze packet `.agent-state/runs/20260814-stage-d-e4-task01-cs-r0/role-review/qa` and validate it at high risk.

- [ ] **Step 7d: Obtain the independent CS verdict**

Obtain independent Spec/Quality PASS `0/0/0`.

- [ ] **Step 7e: Derive and validate the CS handoff**

Derive every CS handoff value from the reviewed commit/tree and raw blobs, validate `handoff.json`, and state the next authority exactly: **only reviewed CS authorizes Task 2 CO local fake-only qualification; C1 and every external action remain blocked.**

---

### Task 2: CO — Qualify the Tracked Four-Operation Operator and CLI

**Files:**

- Modify production owner: `tools/ghb_phase1b/authority_deployment_cli.py`
- Create production helper: `tools/ghb_phase1b/e4_operator.py`
- Create test: `tools/ghb_phase1b/tests/test_e4_operator.py`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: helper and test are `A 100644`; owner/root3 are four `M 100644`; no other path
- Forbidden: every other production/test path, tracked artifacts/generators, public selector switch, starter-pack, benchmark, network, push, host/Home, real Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes: Task 1 handoff and exact fields `CS_REVIEWED_COMMIT`, `CS_REVIEWED_TREE`, the four CS production blob pairs, `CS_TEST_FQN_LIST_SHA256`, `CS_FULL_FQN_COUNT`, `CS_FULL_FQN_LIST_SHA256`, `CS_FULL_SKIP_FQN_LIST_SHA256`.
- Produces: the four public helper signatures and all exact package/journal schemas in the CO contract above.
- Produces: CLI `python3 -m tools.ghb_phase1b.authority_deployment_cli stage-d-e4-operator OPERATION --envelope ABS --result-root ABS`.
- Produces handoff values: `CO_REVIEWED_COMMIT`, `CO_REVIEWED_TREE`, `CO_CLI_BLOB_OID`, `CO_CLI_RAW_SHA256`, `CO_HELPER_BLOB_OID`, `CO_HELPER_RAW_SHA256`, `CO_TEST_FQN_LIST_SHA256`, `CO_FULL_FQN_COUNT`, `CO_FULL_FQN_LIST_SHA256`, `CO_FULL_SKIP_FQN_LIST_SHA256`, `CO_FULL_SKIP_COUNT`, `CO_STALE_FAIL_FQN_LIST_SHA256`, `CO_STALE_ERROR_FQN_LIST_SHA256`, `CO_SELECTED_SLOT_FIELDS_SHA256`, `ROOT3_DIGEST`. `CO_SELECTED_SLOT_FIELDS_SHA256` is `sha256:` plus SHA-256 of canonical JSON bytes for `list(SELECTED_SLOT_FIELDS)`.

- [ ] **Step 1a: Validate the reviewed CS handoff**

Run `bind_reviewed_handoff CS` against Task 1's canonical handoff. Require clean `main`, HEAD/tree equal the reviewed CS pair, and all four production blobs match both Git blob OID and raw SHA-256.

- [ ] **Step 1b: Write the exact 18-method tests-only RED**

Create `E4OperatorTests` with these methods in order:

```python
CO_TEST_METHODS = (
    "test_public_cli_has_exact_four_operation_grammar",
    "test_unknown_operation_flag_field_and_environment_switch_reject",
    "test_manifest_review_envelope_are_closed_canonical_and_acyclic",
    "test_verified_raw_bytes_are_the_only_consumed_values",
    "test_source_blob_argv_cwd_input_target_effect_and_result_root_are_bound",
    "test_duplicate_key_symlink_traversal_duplicate_role_and_replay_reject",
    "test_result_root_is_private_no_replace_and_fsynced",
    "test_exact_utc_parser_rejects_offsets_fraction_naive_and_subclasses",
    "test_c10_passes_builtin_datetime_with_timezone_utc_to_risk_verifier",
    "test_success_and_every_caught_mutation_window_write_one_terminal_record",
    "test_abrupt_death_recovery_classifies_stop_without_second_invocation",
    "test_c9_is_one_canary_close_handoff_and_mandatory_stop",
    "test_c10_is_byte_equal_read_only_with_zero_execution_effects",
    "test_preclose_aggregates_exact_40_selected_slots_with_replacements",
    "test_preclose_boundary_failures_stop_open_and_never_close",
    "test_close_consumes_aggregate_review_and_has_no_execution_capability",
    "test_private_fake_requires_exact_sealed_dependency_type",
    "test_public_path_denies_before_selector_switch_and_cs_canary_owners_stay_stable",
)
```

Each method first calls `_require_operator_surface`, which uses `importlib.util.find_spec("tools.ghb_phase1b.e4_operator")` and requires the module plus CLI `_run_stage_d_e4_operator`. The remaining body contains the full positive/negative assertions and exact effect spies; no test imports a future symbol at module import time. Therefore the reviewed pre-production tree yields exactly 18 named FAILs and no import ERROR.

The fake dependency records calls in an append-only tuple and exposes only fixed callables for package reads, current-state reads, permit issue, reservation, Canary, Screen attempt, risk verify, open/close/handoff, and clock. Subclass, duck mapping, callback, import string, environment fake switch, or `allow_test_seam` other than exact `True` rejects before the first fake call.

- [ ] **Step 2: Run and parse the exact CO RED before production bytes**

Build `co_fqns` by prefixing each `CO_TEST_METHODS` name with `tools.ghb_phase1b.tests.test_e4_operator.E4OperatorTests.`. Run:

```bash
evidence=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-02-co/R0
mkdir -p "$evidence/raw"
set +e
python3 -m unittest -v "${co_fqns[@]}" >"$evidence/raw/red.log" 2>&1
red_exit=$?
set -e
printf '%s\n' "$red_exit" >"$evidence/raw/red.exit"
python3 - "$evidence/raw/red.log" "$evidence/raw/red.exit" "${co_fqns[@]}" <<'PY'
from collections import Counter
from pathlib import Path
import re, sys
log, exit_path, *fqns = sys.argv[1:]
text = Path(log).read_text(encoding="utf-8")
assert Path(exit_path).read_text(encoding="ascii").strip() == "1"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["18"]
assert re.findall(r"^FAILED \(.+\)$", text, re.MULTILINE) == ["FAILED (failures=18)"]
headers = re.findall(r"^(FAIL|ERROR): [^(]+ \(([^)]+)\)$", text, re.MULTILINE)
assert Counter(headers) == Counter(("FAIL", fqn) for fqn in fqns)
assert not re.search(r"^ERROR: ", text, re.MULTILINE)
for token in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
    assert token not in text
print("CO RED exact 18 / 18F / 0E")
PY
```

Before Step 3, require changed paths exactly the new test. CLI, all CS production, root3, artifacts, generator, starter-pack, and benchmark are byte-equal to `CS_REVIEWED_COMMIT`.

- [ ] **Step 3: Implement canonical readers, closed package validation, and durable journal**

Implement the exact CO schemas and signatures defined before Task 1. `load_operator_execution_package` performs this fixed order:

1. validate exact operation and exact `Path` types;
2. open envelope and result-root parents without following any symlink component;
3. read envelope raw bytes once, reject duplicate/noncanonical JSON, validate exact fields/self-digest;
4. open manifest/review through verified absolute paths, read each once, and verify their raw digests before parsing;
5. validate record types, closed fields, acyclic references, one-use review PASS `0/0/0`, time window, and equality of both derived execution binding digests;
6. require literal manifest argv equals `[sys.executable, "-m", "tools.ghb_phase1b.authority_deployment_cli", "stage-d-e4-operator", operation, "--envelope", str(envelope_path), "--result-root", str(result_root)]`, cwd is the canonical source root, and CLI arguments equal manifest values;
7. compute Git blob OIDs and raw SHA-256 from the actual CLI/helper bytes and require exact equality;
8. read every ordered input file once, verify the actual raw digest before parsing, reject duplicate roles/paths/digests, and create the complete immutable tuple of locally validated `VerifiedOperatorInput` instances;
9. call `validate_operator_input_set(operation=operation, manifest=manifest, inputs=inputs)` exactly once, require it returns the identical tuple object, and retain that returned object; this occurs before result-root/journal creation and before any effect;
10. create the private no-replace journal and append `package-validated` only after the cross-record validator succeeds;
11. mark the action id/replay identity consumed in the journal; an existing identity never re-enters an operation.

Every operation receives the same `manifest` object and same validated `inputs` tuple stored in `OperatorPackage`; no operation reopens/reparses an input, reconstructs a manifest, accepts a mapping or accepts an inline override. Forge tests replace an input after digest creation, mutate every local/cross relation, repeat an equal-looking value in manifest/review/envelope, and pass mapping subclasses; all must reject before journal and effects.

- [ ] **Step 4: Implement the fixed dispatcher and four capability sets**

Implement `run_operator_from_envelope` as a constant mapping from the four exact strings to four internal functions. There is no dynamic import, callback, `getattr` by caller text, eval, plugin, or fallback.

`c9-canary` validates C8/current heads, issues/verifies/seals one Canary permit, reserves ordinal one, invokes `run_e4_transport_canary_v3` once, validates/persists its report/receipts, closes Canary, performs `handoff_canary_to_screen`, and ends with Screen H0 unopened/null permit plus `mandatory_stop=True`. Every started invocation is consumed; no loop or retry exists.

`c10-screen-admission` parses `verification_time` with `parse_operator_utc` and calls:

```python
verified = verify_operator_risk_acceptance(
    risk_value,
    now_utc=verification_time,
    expected_authorization_phase="screen",
    expected_bindings=risk_bindings,
)
```

The spy requires `type(verification_time) is datetime` and `verification_time.tzinfo is timezone.utc`; a string is a hard test failure. The function snapshots raw Authority, Canary ledger, and Screen ledger bytes before and after, requires byte equality, and has no permit/open/reserve/adapter/model capability.

`c11-screen-preclose` opens Screen H0→H1, issues/verifies/seals the H1 permit, reserves first H1→H2, iterates the fixed 40 ordered schedule slots, and invokes the reviewed candidate once per reserved attempt. A replacement is allocated only for the existing ledger-proven pre-Popen rule, at most once per slot. It never calls close. It produces this exact aggregate:

```python
PRECLOSE_AGGREGATE_FIELDS = (
    "record_type", "schema_version", "action_id", "source_commit_oid",
    "source_tree_oid", "cli_git_blob_oid", "helper_git_blob_oid",
    "schedule_digest", "decision_contract_digest", "selected_slots",
    "attempt_record_count", "screen_call_count", "generation_call_count",
    "authority_head", "screen_ledger_head", "screen_ledger_raw_sha256",
    "screen_ledger_self_digest",
    "screen_phase_state", "screen_phase_checkpoint", "absence_proofs",
    "aggregate_raw_artifact_digest", "self_digest",
)
SELECTED_SLOT_FIELDS = (
    "position", "slot_id", "original_attempt_ordinal",
    "replacement_attempt_ordinal", "replacement_eligibility_digest",
    "selected_attempt_ordinal", "selected_report_path",
    "selected_report_raw_sha256", "selected_receipt_path",
    "selected_receipt_raw_sha256", "invocation_started",
    "counted_screen_call",
)
```

There are exactly 40 selected-slot rows in schedule order. `attempt_record_count` is derived and may exceed 40. `screen_call_count==40`, `generation_call_count==41`, phase remains `open`, checkpoint is `H2`, every selected call is counted once, and absence proofs reject Generation 42, a 41st Screen call, a third per-slot attempt, or second replacement.

`c11-screen-close` receives a separate exact `_CloseDependencies` value exposing only current state reads, aggregate/review validators, and `close_execution_phase`. It has no adapter, permit, issue, open, reserve, attempt, generation, recovery, or repair member. It requires aggregate/review raw digests, PASS `0/0/0`, exact open H2 heads/counts/selected slots, then calls close once. Drift writes STOP with close count zero.

- [ ] **Step 5: Add exact CLI parsing and production denial**

Before the existing `e4-initial-release` branch in `authority_deployment_cli.main`, add:

```python
if arguments and arguments[0] == "stage-d-e4-operator":
    operation_parser = argparse.ArgumentParser(
        description="Run one reviewed Stage-D e4 operator action"
    )
    operation_parser.add_argument(
        "operation",
        choices=(
            "c9-canary",
            "c10-screen-admission",
            "c11-screen-preclose",
            "c11-screen-close",
        ),
    )
    operation_parser.add_argument("--envelope", required=True, type=Path)
    operation_parser.add_argument("--result-root", required=True, type=Path)
    operator_args = operation_parser.parse_args(arguments[1:])
    return _run_stage_d_e4_operator(
        operation=operator_args.operation,
        envelope=operator_args.envelope,
        result_root=operator_args.result_root,
    )
```

`_run_stage_d_e4_operator` calls `run_operator_from_envelope`, returns its exact exit code, and writes no alternate result. Unknown operations/flags use argparse exit 2. Prejournal package errors print one bounded error and return 64. Durable STOP returns 20.

Before C3, public positive execution must fail before journal effects because `generation_contract.LIVE_SOL_HIGH_GENERATION` is not e4 and `coordinator.run_screen` is not the reviewed candidate. The private exact-type seam alone exercises positive operations in CO tests. Existing exact-eleven `_STAGE_D_PROTOCOL_OWNER_PATHS` remains byte/order-identical except the existing CLI blob content; helper is auxiliary, not a twelfth owner.

- [ ] **Step 6: Run identical GREEN and the complete fake-only security matrix**

Run the identical `co_fqns` selection and require exit 0, `Ran 18`, one `OK`, no header/skip. Run affected modules `test_authority_deployment_cli`, `test_operator_risk_acceptance`, `test_execution_ledger`, `test_transport_canary`, `test_e4_screen_execution`, and `test_e4_operator`, with count derived from a fresh FQN list. Run security modules `test_external_execution_lock`, `test_formal_hard_deny`, `test_stage_d_security_regressions`, and `test_e4_phase_security_mutations` with the same derived-count parser.

For every simulated mutation prefix, inject one exception immediately before and after the mutation and journal fsync. Require either zero mutation plus STOP or exact completed prefix plus STOP, never SUCCESS. Simulate abrupt death by omitting the terminal event, then use a fresh recovery action id; require one STOP, unchanged invocation counter, and zero second operation calls.

Effect spies require exact integer zero for network connect, push, host/Home write, real Authority/socket, provider/API/model, real Canary, real Screen, sudo, and deletion outside temporary roots. Fake method calls are recorded separately and cannot increment real effect counters.

- [ ] **Step 7: Enumerate the post-CO full suite and run the phase sentinel**

Enumerate sorted unique full FQNs from the exact candidate tree using the Task 1 enumeration algorithm. Require the list equals the reviewed CS list plus exactly the 18 `co_fqns`; derive `CO_FULL_FQN_COUNT` from its line count and `CO_FULL_FQN_LIST_SHA256` from raw list bytes.

Run the exact FQN list once with verbosity 2. The literal parser reads the saved exit and raw log, requires exactly one `Ran CO_FULL_FQN_COUNT` line, one terminal summary, exact predecessor stale Task9 FAIL and ERROR FQN sets, the reviewed CS skip FQN list byte-equal, and no extra header/import/fixture/environment failure. Derive `CO_FULL_SKIP_COUNT`, `CO_FULL_SKIP_FQN_LIST_SHA256`, `CO_STALE_FAIL_FQN_LIST_SHA256`, and `CO_STALE_ERROR_FQN_LIST_SHA256` from the actual parsed lists. No numeric full/skip expectation is written into this plan.

Compile `authority_deployment_cli.py` and `e4_operator.py`. AST/static gates require the exact public signatures/field tuples, four-entry literal dispatcher, one parse per verified input, no dynamic import/eval/callback, close dependency surface without forbidden members, and public denial before source switch.

- [ ] **Step 8a: Update root state and run the exact-six candidate gates**

Update root3 with `apply_patch`. Run strict root validators, full self-check, byte caps, exact-six path/mode/status parser, protected-zero, `git diff --check`, compile/static gates, and clean-index checks.

- [ ] **Step 8b: Commit exact six**

Commit:

```bash
git add -- \
  tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/e4_operator.py \
  tools/ghb_phase1b/tests/test_e4_operator.py \
  task_plan.md findings.md progress.md
git commit -m "feat(stage-d): qualify e4 operator"
```

Require sole parent `CS_REVIEWED_COMMIT`, exact subject and exact-six scope.

- [ ] **Step 8c: Freeze and validate the CO R0 packet**

Freeze `.agent-state/runs/20260814-stage-d-e4-task02-co-r0/role-review/security`, including tests-only RED patch, all raw GREEN/sentinel/effect/mutation-window evidence, actual FQN lists, actual CLI/helper bytes, schema manifests, and clean handoff. Validate it at high risk.

- [ ] **Step 8d: Obtain the independent CO verdict**

Obtain independent Spec/Quality/Security PASS `0/0/0`.

- [ ] **Step 8e: Derive and validate the CO handoff**

Derive and validate Task 2 `handoff.json`. The exact next-authority sentence is: **only reviewed CO authorizes Task 3 C1 raw source hardening from `CO_REVIEWED_COMMIT/TREE`; C2, push, host, Authority, provider/model, Canary, Screen, and close remain blocked.**

---
### Task 3: C1 — Harden and Freeze the Reviewed CO Source Baseline

**Files:**

- Modify production: `tools/ghb_phase1b/frozen_inputs.py`
- Modify tests: `tools/ghb_phase1b/tests/test_frozen_inputs.py`
- Modify tests: `tools/ghb_phase1b/tests/test_task9_freeze.py`
- Modify independent tests: `docs/evidence/test_stage_d_e4_clean_source_verifier.py`
- Modify independent verifier: `docs/evidence/stage_d_e4_clean_source_verifier.py`
- Replace tracked baseline: `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: six `M 100644` implementation/oracle/artifact paths plus three `M 100644` root-state paths
- Forbidden: every other production/test/artifact/generator path, selector switch, network, push, host/Home, real Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 2 handoff values `CO_REVIEWED_COMMIT`, `CO_REVIEWED_TREE`, `CO_CLI_BLOB_OID`, `CO_CLI_RAW_SHA256`, `CO_HELPER_BLOB_OID`, `CO_HELPER_RAW_SHA256`, `CO_TEST_FQN_LIST_SHA256`, `CO_FULL_FQN_COUNT`, `CO_FULL_FQN_LIST_SHA256`, `CO_FULL_SKIP_COUNT`, `CO_FULL_SKIP_FQN_LIST_SHA256`, `CO_STALE_FAIL_FQN_LIST_SHA256`, `CO_STALE_ERROR_FQN_LIST_SHA256`, `CO_SELECTED_SLOT_FIELDS_SHA256`, and `ROOT3_DIGEST`.
- Consumes reviewed CS blob values for `adapter.py`, `coordinator.py`, `g10_wiring.py`, and `transport_canary.py`; their equality at `CO_REVIEWED_TREE` is re-proved rather than assumed.
- Produces `C1_REVIEWED_COMMIT`, `C1_REVIEWED_TREE`, `C1_FROZEN_INPUTS_BLOB_OID`, `C1_BASELINE_ARTIFACT_RAW_SHA256`, `C1_PROTOCOL_OWNER_SET_DIGEST`, `C1_AUXILIARY_SOURCE_SET_DIGEST`, `C1_SOURCE_ORACLE_SET_DIGEST`, `C1_INDEPENDENT_VERIFIER_BLOB_OID`, `C1_FULL_FQN_COUNT`, `C1_FULL_FQN_LIST_SHA256`, `C1_FULL_SKIP_COUNT`, `C1_FULL_SKIP_FQN_LIST_SHA256`, `C1_STALE_FAIL_FQN_LIST_SHA256`, `C1_STALE_ERROR_FQN_LIST_SHA256`, and `ROOT3_DIGEST`.

- [ ] **Step 1: Validate the reviewed CO handoff and enumerate the candidate inventory**

Run `bind_reviewed_handoff CO` and `bind_reviewed_handoff CS` against their canonical handoffs. Require clean tracked/index state, `HEAD==CO_REVIEWED_COMMIT`, its tree equals `CO_REVIEWED_TREE`, and sole parent equals `CS_REVIEWED_COMMIT`.

Enumerate the sorted unique FQN list from this exact tree with the Task 1 enumeration program. Require its raw SHA-256 and line count equal `CO_FULL_FQN_LIST_SHA256` and `CO_FULL_FQN_COUNT`. Execute that list once only if the CO packet does not already contain a byte-validated run for `CO_REVIEWED_TREE`; parse the single `Ran` line, terminal summary, ordered skipped FQNs, exact stale FAIL FQNs and exact stale ERROR FQNs, and require all four digests equal the named CO handoff fields.

Resolve every source blob directly:

```bash
for path in \
  tools/ghb_phase1b/adapter.py \
  tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/g10_wiring.py \
  tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/e4_operator.py
do
  git ls-tree "$CO_REVIEWED_TREE" -- "$path"
  git show "$CO_REVIEWED_TREE:$path" | sha256sum
done
```

The parser requires one regular blob per path, matches all six named CS/CO raw digests, and rejects a submodule, symlink, missing path, duplicate line, or blob/raw mismatch. This is the fresh C1 source base.

- [ ] **Step 2: Add the exact tests-only sixteen-failure RED**

Edit only the three test files. In the existing four methods below, add the named subtests without changing method names:

```python
C1_RED_METHODS = (
    "tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_record_requires_seven_immutable_owners_and_exact_four_changes",
    "tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_digest_rejects_shape_order_and_value_drift",
    "tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift",
    "docs.evidence.test_stage_d_e4_clean_source_verifier.StageDE4CleanSourceVerifierTests.test_raw_git_recompute_matches_exact_task9_freeze",
)
```

The exact ordered witnesses are four forged selector summaries for `authorization.py`, `coordinator.py`, `live_boundary.py`, `transport_canary.py`; one hidden immutable raw drift for `external_execution_lock.py`; one equal before/after `authorization.py` pair; two auxiliary raw drifts for `g10_wiring.py` and `e4_operator.py`; four unchanged selector pairs in the Task9 artifact oracle; and four raw selector equalities in the independent verifier. Every witness uses `subTest(control=CONTROL, path=PATH)` and requires a message containing respectively `did not change`, `immutable`, `did not change`, `auxiliary`, `selector did not change`, or `selector did not change`.

Before running RED, require `git diff --name-only` contains only the three test paths and all production, artifacts, generator, root3, starter-pack, and benchmark paths are byte-equal to `CO_REVIEWED_COMMIT`.

- [ ] **Step 3: Run and literally parse RED**

```bash
c1_dir=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-03-c1/R0
mkdir -p "$c1_dir/raw"
c1_red=(
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_record_requires_seven_immutable_owners_and_exact_four_changes
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_digest_rejects_shape_order_and_value_drift
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift
  docs.evidence.test_stage_d_e4_clean_source_verifier.StageDE4CleanSourceVerifierTests.test_raw_git_recompute_matches_exact_task9_freeze
)
set +e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest -v "${c1_red[@]}" >"$c1_dir/raw/red.log" 2>&1
c1_red_exit=$?
set -e
printf '%s\n' "$c1_red_exit" >"$c1_dir/raw/red.exit"
python3 - "$c1_dir/raw/red.log" "$c1_dir/raw/red.exit" "${c1_red[@]}" <<'PY'
from pathlib import Path
import re, sys
log, exit_path, *fqns = sys.argv[1:]
text = Path(log).read_text(encoding="utf-8")
assert Path(exit_path).read_text(encoding="ascii").strip() == "1"
assert re.findall(r"^Ran ([0-9]+) tests? in ", text, re.MULTILINE) == ["4"]
assert re.findall(r"^FAILED \(.+\)$", text, re.MULTILINE) == ["FAILED (failures=16)"]
assert len(re.findall(r"^FAIL: ", text, re.MULTILINE)) == 16
assert not re.search(r"^ERROR: ", text, re.MULTILINE)
for fqn in fqns:
    assert fqn.rsplit(".", 1)[1] in text
for control, count in (
    ("forged selector summary", 4),
    ("hidden immutable raw drift", 1),
    ("unchanged selector pair", 1),
    ("auxiliary raw drift", 2),
    ("unchanged artifact selector pair", 4),
    ("raw selector equality", 4),
):
    assert text.count("control='" + control + "'") == count
for token in ("ModuleNotFoundError", "ImportError: cannot import", "SyntaxError:", "unittest.loader._FailedTest"):
    assert token not in text
print("C1 RED exact 4 / 16F / 0E")
PY
```

Expected: the test process exits 1; the parser exits 0 only for the exact sixteen named subtest failures.

- [ ] **Step 4: Implement raw owner and auxiliary-source closure**

Keep `_STAGE_D_PROTOCOL_OWNER_PATHS` byte/order-identical at eleven paths, `_STAGE_D_PROTOCOL_SELECTOR_PATHS` at the exact four selectors, and `_STAGE_D_PROTOCOL_IMMUTABLE_PATHS` at the exact seven remaining owners. Add only:

```python
_STAGE_D_OPERATOR_AUXILIARY_SOURCE_PATHS = (
    "tools/ghb_phase1b/g10_wiring.py",
    "tools/ghb_phase1b/e4_operator.py",
)
```

`stage_d_protocol_selector_change_record` resolves both tree OIDs, reads all eleven owner raw blobs before summaries, requires raw equality for every immutable owner and raw inequality for every selector. It also reads both auxiliary paths and requires raw equality across the C1→future-C3 relation. `stage_d_protocol_selector_change_digest` revalidates these pair relations from size/digest summaries and rejects shape/order/type drift.

The production baseline builder and independent verifier both emit this exact twelve-field tracked artifact:

```python
TASK8_8_FIELDS = (
    "record_type", "schema_version", "reviewed_co_commit", "reviewed_co_tree",
    "protocol_closure_record", "protocol_closure_digest",
    "immutable_owner_paths", "selector_owner_paths",
    "auxiliary_source_blobs", "auxiliary_source_digest",
    "post_co_test_inventory", "self_digest",
)
POST_CO_TEST_INVENTORY_FIELDS = (
    "fqn_count", "fqn_list_raw_sha256", "skip_count",
    "skip_fqn_list_raw_sha256", "stale_fail_fqn_list_raw_sha256",
    "stale_error_fqn_list_raw_sha256",
)
AUXILIARY_SOURCE_BLOB_FIELDS = ("path", "git_blob_oid", "raw_sha256")
```

`record_type="stage_d_e4_task8_8_operator_source_closure_v1"` and `schema_version=1`. Owner arrays have exact lengths seven and four. Auxiliary entries are ordered as the literal tuple and bind raw Git blobs from `CO_REVIEWED_TREE`. `post_co_test_inventory` receives only values parsed in Step 1. `self_digest` uses the canonical-empty-self rule. The independent verifier does not import `frozen_inputs` or the generator.

Expose exact independent signatures:

```text
recompute_task8_8_operator_baseline(repo: Path, *, reviewed_co_commit: str, reviewed_co_tree: str, fqn_list_path: Path, skip_fqn_list_path: Path, stale_fail_fqn_list_path: Path, stale_error_fqn_list_path: Path) -> dict[str, object]
validate_task9_candidate_artifacts(repo: Path, *, artifact_dir: Path, baseline_commit: str, baseline_tree: str, scope_base_commit: str, scope_base_tree: str, post_tree: str) -> dict[str, bool]
```

The CLI subcommand `baseline` requires all eight corresponding flags and has no identity/count default. `validate_task9_candidate_artifacts` requires a fresh directory containing exactly the four Task9 filenames, reads all eleven owner plus two auxiliary raw blobs at the supplied trees, proves 7 equality/4 inequality/2 auxiliary equality, and returns exactly `{"canary": True, "schedule": True, "screen": True, "source": True}`.

- [ ] **Step 5: Build the baseline twice and install it only by patch**

Run the production builder and independent `baseline` CLI against `CO_REVIEWED_COMMIT/TREE` and the four raw inventory lists from Step 1. Each writes sorted indent-2 UTF-8 with one terminal LF. Require `cmp` equality, exact twelve fields, exact seven/four/two cardinalities, and all Git blob OIDs/raw digests match fresh `git cat-file` output.

Generate a patch that replaces only `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`, pass those bytes to `apply_patch`, then require the tracked bytes equal both independently built files. Record both literal argv arrays, candidate raw digests, generated patch digest, and installed raw digest. Never copy or seed any rejected artifact.

- [ ] **Step 6: Run identical GREEN, affected/security suites, and the dynamic full sentinel**

Run the identical `c1_red` array and require exit 0, `Ran 4`, exactly one `OK`, no FAIL/ERROR/skip header. Run `test_frozen_inputs`, `test_task9_freeze`, and the independent verifier tests with a fresh FQN list and parsed count. Run `test_authority_deployment`, `test_completion_authority_service`, `test_execution_ledger`, and `test_e4_phase_security_mutations` with another fresh list; require exit 0 and no skipped header unless its exact skipped FQN list is frozen.

Re-enumerate the entire suite. Require the FQN-list bytes equal the Step 1 CO list, since Task 3 adds no method; derive `C1_FULL_FQN_COUNT` and all list digests from these bytes. Execute it once, parse one `Ran`, exact CO stale FAIL/ERROR FQN sets and exact CO skipped FQN list, and reject any extra header or import/fixture/environment failure. Do not encode a historical suite count.

Compile every changed Python file. Run AST/static checks for the exact eleven owner order, seven/four partition, two auxiliary paths, twelve artifact fields, independent no-import rule, explicit commit/tree arguments, and absence of identity/count defaults. Effect counters for network, push, host/Home, real Authority/socket, provider/model, Canary, Screen, sudo, and deletion are exact integer zero.

- [ ] **Step 7a: Update root state and run the exact-nine candidate gates**

Update root3 by `apply_patch`. Run strict root validators, full root-state self-check, byte caps, exact-nine path/mode/status parser, protected-zero, `git diff --check`, compile/static gates, and clean-index checks.

- [ ] **Step 7b: Commit exact nine**

```bash
git add -- \
  docs/evidence/stage_d_e4_clean_source_verifier.py \
  docs/evidence/test_stage_d_e4_clean_source_verifier.py \
  docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json \
  findings.md progress.md task_plan.md \
  tools/ghb_phase1b/frozen_inputs.py \
  tools/ghb_phase1b/tests/test_frozen_inputs.py \
  tools/ghb_phase1b/tests/test_task9_freeze.py
git commit -m "fix(stage-d): harden operator-qualified source baseline"
```

Require sole parent `CO_REVIEWED_COMMIT`, exact subject, exact-nine scope, and no post-commit tracked/index dirt. Rebuild the artifact independently from the committed pair and require byte equality.

- [ ] **Step 7c: Freeze and validate the C1 R0 packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task03-c1-r0/role-review/security` at high risk.

- [ ] **Step 7d: Obtain the independent C1 verdict**

Obtain independent Spec/Quality/Security PASS `0/0/0`.

- [ ] **Step 7e: Derive and validate the C1 handoff**

Derive and validate Task 3 `handoff.json`. The exact next-authority sentence is: **only reviewed C1 authorizes Task 4 C2 docs-only direct-parent scope authorization; C3 source switch and every external action remain blocked.**

---

### Task 4: C2 — Authorize the Direct-Parent C3 Source-Freeze Scope

**Files:**

- Create: `docs/superpowers/specs/2026-08-14-stage-d-e4-task9-scope-authorization.md`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: one `A 100644` specification and three `M 100644` root-state files
- Forbidden: all production, tests, artifacts, generators, starter-pack, benchmark, network, push, host/Home, Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 3 values `C1_REVIEWED_COMMIT`, `C1_REVIEWED_TREE`, `C1_BASELINE_ARTIFACT_RAW_SHA256`, `C1_PROTOCOL_OWNER_SET_DIGEST`, `C1_AUXILIARY_SOURCE_SET_DIGEST`, `C1_FULL_FQN_COUNT`, `C1_FULL_FQN_LIST_SHA256`, `C1_FULL_SKIP_COUNT`, `C1_FULL_SKIP_FQN_LIST_SHA256`, `C1_STALE_FAIL_FQN_LIST_SHA256`, `C1_STALE_ERROR_FQN_LIST_SHA256`, and `ROOT3_DIGEST`.
- Produces `C2_REVIEWED_COMMIT`, `C2_REVIEWED_TREE`, `C2_SCOPE_BLOB_OID`, `C2_SCOPE_RAW_SHA256`, `C2_EXACT25_PATH_LIST_SHA256`, `C2_STAGED18_PATH_LIST_SHA256`, `C2_ASSIGNMENT_FQN_LIST_SHA256`, and `ROOT3_DIGEST`.

- [ ] **Step 1: Run the docs-only negative preflight**

Run `bind_reviewed_handoff C1` against Task 3's canonical handoff. Require `HEAD==C1_REVIEWED_COMMIT`, tree equality, clean tracked/index status, and absence of the new authorization path.

Write these preflight facts to the ignored C2 evidence directory and parse them:

```bash
c2_dir=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-04-c2/R0
mkdir -p "$c2_dir/raw"
git diff --name-status "$C1_REVIEWED_COMMIT" >"$c2_dir/raw/preflight.diff"
git status --porcelain=v1 --untracked-files=no >"$c2_dir/raw/preflight.status"
test ! -e docs/superpowers/specs/2026-08-14-stage-d-e4-task9-scope-authorization.md
test ! -s "$c2_dir/raw/preflight.diff"
test ! -s "$c2_dir/raw/preflight.status"
```

Expected: both captured files are empty and the future spec does not exist. This proves C2 begins without executable/oracle/artifact drift.

- [ ] **Step 2: Write the closed authorization specification**

Create the spec with these exact sections: Authority and direct parent; exact25 tracked scope; exact18 staged source inputs; eleven selector assignment witnesses; tests-first RED and identical GREEN; four fresh artifact names; independent raw validation; dynamic post-CO inventory; operator blob preservation; protected-zero/effect policy; commit/review/handoff; expiration on drift.

The document names `C1_REVIEWED_COMMIT/TREE` from the validated handoff as the only direct source base. It lists the same exact seven production paths, ten test paths, one generator, four artifacts, and root3 paths used by Task 5. It freezes the eleven assignment FQN strings and the two artifact FQN strings, but freezes no future C3 commit/tree, Git blob, generated artifact digest, suite count, skip count, head, permit, action id, or time. Those values are explicitly “derived at Task 5 and frozen in the named C3 handoff field.”

It authorizes only a Task 5 candidate with sole parent `C2_REVIEWED_COMMIT`, exact subject `feat(stage-d): freeze operator-qualified e4 source`, exact25 scope, staged-real-blob artifact generation, 7/4 owner relation, two auxiliary equality relation, CLI/helper raw preservation, and no runtime/test/generator edit after the selector-switch checkpoint.

- [ ] **Step 3a: Parse and freeze the C2 scope identities**

Use a Python parser to read the spec as UTF-8, extract every backticked tracked path and FQN from its closed tables, reject duplicates, require exact set equality with Task 5's literal exact25/staged18/assignment11/artifact2 lists, and save their newline-list SHA-256 values.

- [ ] **Step 3b: Update root state and run the exact-four candidate gates**

Update root3 by `apply_patch`. Require `git diff --name-status` equals one added spec plus three modified root files. Run strict root validators, full root-state self-check, byte caps, protected-zero, `git diff --check`, and clean index.

- [ ] **Step 3c: Commit exact four**

```bash
git add -- \
  docs/superpowers/specs/2026-08-14-stage-d-e4-task9-scope-authorization.md \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): authorize operator-qualified e4 freeze"
```

Require sole parent `C1_REVIEWED_COMMIT`, exact subject, exact-four scope, and no executable/oracle/artifact diff.

- [ ] **Step 3d: Freeze and validate the C2 R0 packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task04-c2-r0/role-review/plan-consistency` at high risk.

- [ ] **Step 3e: Obtain the independent C2 verdict**

Obtain independent Spec/Plan/Quality PASS `0/0/0`.

- [ ] **Step 3f: Derive and validate the C2 handoff**

Derive and validate Task 4 `handoff.json`. The exact next-authority sentence is: **only reviewed C2 authorizes Task 5 C3 tests-first exact25 selector freeze; push, host, Authority, provider/model, Canary, Screen, and close remain blocked.**

---

### Task 5: C3 — Switch the Final e4 Selectors and Freeze Real Staged Bytes

**Files:**

- Modify production: `tools/ghb_phase1b/generation_contract.py`
- Modify production: `tools/ghb_phase1b/auth_route.py`
- Modify production: `tools/ghb_phase1b/authorization.py`
- Modify production: `tools/ghb_phase1b/manifest.py`
- Modify production: `tools/ghb_phase1b/live_boundary.py`
- Modify production: `tools/ghb_phase1b/coordinator.py`
- Modify production: `tools/ghb_phase1b/transport_canary.py`
- Modify tests: `tools/ghb_phase1b/tests/test_generation_contract.py`
- Modify tests: `tools/ghb_phase1b/tests/test_auth_route.py`
- Modify tests: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Modify tests: `tools/ghb_phase1b/tests/test_manifest.py`
- Modify tests: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Modify tests: `tools/ghb_phase1b/tests/test_coordinator.py`
- Modify tests: `tools/ghb_phase1b/tests/test_egress_integration.py`
- Modify tests: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`
- Modify tests: `tools/ghb_phase1b/tests/test_transport_canary.py`
- Modify tests: `tools/ghb_phase1b/tests/test_task9_freeze.py`
- Modify generator: `docs/superpowers/scripts/stage_d_e4_task9_freeze.py`
- Replace artifact: `docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json`
- Replace artifact: `docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json`
- Replace artifact: `docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json`
- Replace artifact: `docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: twenty-five `M 100644` paths; staged source input set is the generator plus seven production plus ten test paths, exactly eighteen
- Forbidden: every other path, any edit to `adapter.py`, `g10_wiring.py`, `authority_deployment_cli.py`, `e4_operator.py`, `frozen_inputs.py`, starter-pack, benchmark, network, push, host/Home, real Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes all reviewed Task 4 values and Task 3 values `C1_REVIEWED_COMMIT/TREE`, baseline/artifact/source/inventory digests, plus reviewed CS/CO raw identities for `adapter.py`, `g10_wiring.py`, `authority_deployment_cli.py`, and `e4_operator.py`.
- Produces only after review: `C3_REVIEWED_COMMIT`, `C3_REVIEWED_TREE`, `C3_STAGED18_TREE`, `C3_STAGED18_PATH_LIST_SHA256`, `C3_EXACT25_PATH_LIST_SHA256`, `C3_RUNTIME_CLOSURE_DIGEST`, `C3_TEST_ORACLE_SET_DIGEST`, `C3_GENERATOR_BLOB_OID`, `C3_ARTIFACT_SET_DIGEST`, `C3_CLI_BLOB_OID`, `C3_CLI_RAW_SHA256`, `C3_HELPER_BLOB_OID`, `C3_HELPER_RAW_SHA256`, `C3_FULL_FQN_COUNT`, `C3_FULL_FQN_LIST_SHA256`, `C3_FULL_SKIP_COUNT`, `C3_FULL_SKIP_FQN_LIST_SHA256`, `C3_REVIEW_PACKET_PATH`, `C3_FULL_FQN_PACKET_RELATIVE_PATH`, `C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH`, `C3_FQN_LIST_FORMAT_VERSION`, and `ROOT3_DIGEST`. Before review, the same Git candidate is named only `C3_COMMIT` and `C3_TREE`.

- [ ] **Step 1: Validate C2 and freeze the exact RED identities**

Install/verify the common handoff helper; run `bind_reviewed_handoff C2`, `bind_reviewed_handoff C1`, `bind_reviewed_handoff CO`, and `bind_reviewed_handoff CS` against their canonical handoffs; then require `HEAD==C2_REVIEWED_COMMIT`, the C2 sole parent equals `C1_REVIEWED_COMMIT`, all trees match Git, tracked/index state is clean, and the authorization spec parser reproduces the exact25/staged18/FQN digests.

Freeze this exact assignment list:

```python
C3_ASSIGNMENTS = (
    ("generation_contract.py", "LIVE_SOL_HIGH_GENERATION", "E4_SOL_HIGH_GENERATION"),
    ("auth_route.py", "AUTH_ROUTE_RECORD_TYPE", "_DORMANT_E4_AUTH_ROUTE_RECORD_TYPE"),
    ("auth_route.py", "AUTH_ROUTE_CONTRACT_ID", "_DORMANT_E4_AUTH_ROUTE_CONTRACT_ID"),
    ("auth_route.py", "AUTH_ROUTE_EXPERIMENT_GENERATION", "_DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION"),
    ("auth_route.py", "build_auth_route_contract", "build_e4_auth_route_contract_v2"),
    ("auth_route.py", "validate_auth_route_contract", "validate_e4_auth_route_contract_v2"),
    ("authorization.py", "validate_authorization_packet", "validate_e4_authorization_packet_v2"),
    ("manifest.py", "validate_manifest", "validate_e4_manifest_v2"),
    ("live_boundary.py", "validate_live_boundary", "validate_e4_boundary_candidate_v2"),
    ("coordinator.py", "run_screen", "run_e4_screen_attempt_candidate_v1"),
    ("transport_canary.py", "run_transport_canary", "run_e4_transport_canary_v3"),
)
```

- [ ] **Step 2a: Write the exact C3 assignment and artifact tests first**

Edit only the ten named test files. Make the eleven existing FQNs assert identity, not string equivalence:

- [ ] **Step 2b: Run the exact eleven-plus-two RED**

```bash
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
artifact_fqns=(
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
  tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
)
c3_dir=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-05-c3/R0
mkdir -p "$c3_dir/raw"
set +e
python3 -m unittest -v "${assignment_fqns[@]}" >"$c3_dir/raw/assignment-red.log" 2>&1
assignment_exit=$?
python3 -m unittest -v "${artifact_fqns[@]}" >"$c3_dir/raw/artifact-red.log" 2>&1
artifact_exit=$?
set -e
printf '%s\n' "$assignment_exit" >"$c3_dir/raw/assignment-red.exit"
printf '%s\n' "$artifact_exit" >"$c3_dir/raw/artifact-red.exit"
```

The literal parser requires assignment exit 1, `Ran 11`, `FAILED (failures=11)`, and one FAIL header for every ordered assignment FQN. It requires artifact exit 1, `Ran 2`, exact one FAIL for the first artifact FQN and exact one ERROR for the second, matching the stale sets frozen by C1. It rejects every other header, skip, import, fixture, or environment error.

Before the first production/generator edit, require changed paths are exactly the ten tests and production plus four artifacts remain byte-equal to `C2_REVIEWED_COMMIT`.

- [ ] **Step 3: Prepare the generator before the final selector-switch checkpoint**

Modify `stage_d_e4_task9_freeze.py` to require literal flags `--source-root`, `--task8-8-commit`, `--task8-8-tree`, `--task9-scope-base-commit`, `--task9-scope-base-tree`, and `--output-dir`. It accepts no candidate commit, no default identity, and an empty nonsymlink output directory only.

The generator reads the index through Git object commands, not worktree files. It freezes the exact generator + seven production + ten test staged blobs; reconstructs the exact eleven owner closure and the two auxiliary blobs; requires the reviewed C1 baseline, C2 direct parent, 7 immutable equality, 4 selector inequality, CLI/helper equality, and the C1 FQN inventory; emits exactly four canonical one-line JSON files.

Update test/generator schema assertions now. Run compile/static tests, then record raw SHA-256 for every exact18 worktree input. No runtime selector assignment has changed yet, so the eleven assignment RED remains byte-identical when rerun.

- [ ] **Step 4: Apply the eleven selector assignments as the final runtime/test/generator edit**

Apply exactly:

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

The final line edit establishes the switch checkpoint. Record the exact18 worktree path/digest list immediately. From this point through commit, no production, test, or generator byte may change. Any such drift invalidates the candidate and restarts Task 5 from reviewed C2 and the original RED.

- [ ] **Step 5: Stage exact eighteen and derive artifacts from the real staged tree**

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
git diff --cached --name-only "$C2_REVIEWED_COMMIT" | LC_ALL=C sort >"$c3_dir/staged18.paths"
test "$(wc -l <"$c3_dir/staged18.paths")" -eq 18
test -z "$(git diff --name-only)"
git diff --cached --raw --no-abbrev "$C2_REVIEWED_COMMIT" >"$c3_dir/staged18.raw"
```

Parse every raw line as mode `100644` to mode `100644`, two lowercase 40-hex object ids, status `M`, one tab, and the path. Require unique set equality with the spec's staged18 list, and match each new blob and raw digest to the switch-checkpoint list. Set `C3_STAGED18_TREE="$(git write-tree)"`.

Create one fresh empty ignored directory. Run the generator with `C1_REVIEWED_COMMIT/TREE`, `C2_REVIEWED_COMMIT/TREE`, and that output path. Then run:

```python
result = validate_task9_candidate_artifacts(
    repo,
    artifact_dir=artifact_dir,
    baseline_commit=C1_REVIEWED_COMMIT,
    baseline_tree=C1_REVIEWED_TREE,
    scope_base_commit=C2_REVIEWED_COMMIT,
    scope_base_tree=C2_REVIEWED_TREE,
    post_tree=C3_STAGED18_TREE,
)
assert result == {"canary": True, "schedule": True, "screen": True, "source": True}
```

Require exactly four regular canonical one-line files. Independent validation recomputes raw Git bytes, exact 7/4/2 relations, exact 40 unique ordered Screen slots, Canary caps `(1,0,1,0)`, Screen caps `(40,1,80,1)`, Generation cap 41, and null permit/issue/intent/marker fields. It never imports the generator.

- [ ] **Step 6: Replace the exact four artifacts only through `apply_patch`**

Generate one patch with four `Update File` sections from the fresh output, pass its exact bytes once to `apply_patch`, and require each tracked artifact is byte-equal to its fresh counterpart. Hash the fresh directory, patch bytes, and tracked set. Re-hash the exact18 worktree/index inputs and require equality with the switch checkpoint; only the four artifacts may be newly unstaged.

Update root3 by `apply_patch`, stage the four artifacts plus root3, and parse:

```bash
git add -- \
  docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json \
  docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json \
  docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json \
  docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json \
  findings.md progress.md task_plan.md
git diff --cached --name-only "$C2_REVIEWED_COMMIT" | LC_ALL=C sort >"$c3_dir/exact25.paths"
git diff --cached --raw --no-abbrev "$C2_REVIEWED_COMMIT" >"$c3_dir/exact25.raw"
test "$(wc -l <"$c3_dir/exact25.paths")" -eq 25
```

Require exact set equality with the C2 exact25 list, all twenty-five entries `M 100644`, no unstaged tracked file, and exact18 input hashes still equal.

- [ ] **Step 7: Run identical GREEN and the complete dynamic acceptance ladder**

Run the identical `assignment_fqns` and `artifact_fqns`; require respectively `Ran 11 / OK` and `Ran 2 / OK`, no skip or other header. Run the nine selector-related modules named in C2 using a freshly enumerated FQN list and literal count parser. Run security modules `test_external_execution_lock`, `test_formal_hard_deny`, `test_stage_d_security_regressions`, and `test_e4_phase_security_mutations`.

Enumerate the full suite from the staged candidate, require its newline-list bytes equal the C1 list because Task 5 adds no method, and run exactly that list once. Parse exit 0, one `Ran C3_FULL_FQN_COUNT`, one success terminal, and the exact C1 skip FQN list. There must be no stale FAIL/ERROR header.

- [ ] **Step 7b: Persist the canonical C3 inventory inside the standard packet**

Set `C3_REVIEW_PACKET_PATH=.agent-state/runs/20260814-stage-d-e4-task05-c3-r0/role-review/security`, `C3_FULL_FQN_PACKET_RELATIVE_PATH=evidence/full-fqns-v1.txt`, `C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH=evidence/skipped-fqns-v1.txt`, and `C3_FQN_LIST_FORMAT_VERSION=sorted-unique-unittest-fqn-v1`. Persist the exact enumerated full-FQN bytes and exact parsed skip-FQN bytes at those two packet-relative paths. Each file is UTF-8, one FQN per line, `LC_ALL=C` sorted, unique, has exactly one final LF, and has no blank/control line. Reopen them, derive the two counts and raw SHA-256 values from those actual packet files, and require equality with `C3_FULL_FQN_COUNT`, `C3_FULL_FQN_LIST_SHA256`, `C3_FULL_SKIP_COUNT`, and `C3_FULL_SKIP_FQN_LIST_SHA256`. Record both files as named authenticated handoff evidence artifacts; an arbitrary task-local copy is not a producer.

Compile all Python sources using:

```bash
while IFS= read -r path
do
  python3 -m py_compile "$path"
done < <(find tools/ghb_phase1b docs/evidence docs/superpowers/scripts -type f -name '*.py' -print | LC_ALL=C sort)
```

Revalidate both fresh and tracked artifact directories independently. Run exact25/protected-zero, strict root validators, full root-state self-check, byte caps, `git diff --check`, AST selector identity, exact owner/auxiliary closure, CLI/helper blob equality, switch-checkpoint immutability, and zero network/push/host/Home/real-Authority/socket/provider/model/Canary/Screen/sudo/deletion effects.

- [ ] **Step 8a: Commit exact twenty-five**

```bash
git commit -m "feat(stage-d): freeze operator-qualified e4 source"
```

Set `C3_COMMIT="$(git rev-parse HEAD)"` and `C3_TREE="$(git rev-parse 'HEAD^{tree}')"`. Require sole parent `C2_REVIEWED_COMMIT`, exact subject, exact25 path/mode/type set, committed tree contains `C3_STAGED18_TREE` blobs at all eighteen paths, all four artifacts validate against candidate `C3_TREE`, CLI/helper blobs equal reviewed CO, both standard-packet inventory files remain byte-equal to Step 7b, and tracked/index state is clean. `C3_REVIEWED_COMMIT` and `C3_REVIEWED_TREE` do not exist yet and are forbidden in this pre-review gate.

- [ ] **Step 8b: Freeze and validate the C3 R0 packet**

Complete and validate `C3_REVIEW_PACKET_PATH` at high risk, including both inventory files and their raw digests/counts/format version.

- [ ] **Step 8c: Obtain the independent C3 verdict**

Obtain independent Spec/Quality/Security PASS `0/0/0`.

- [ ] **Step 8d: Derive and validate the C3 handoff**

Only after the actual result PASS, set `C3_REVIEWED_COMMIT=C3_COMMIT` and `C3_REVIEWED_TREE=C3_TREE`. Derive and validate Task 5 `handoff.json`, including the standard packet path, both packet-relative inventory paths, both actual raw digests/counts, and format version. The exact next-authority sentence is: **only reviewed C3 authorizes Task 6 C4 detached local source verification; push and all host/live actions remain blocked.**

---

### Task 6: C4 — Verify the Source and Artifacts in a Detached Local Clone

**Files:**

- Replace evidence: `docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json`
- Replace evidence: `docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json`
- Replace evidence: `docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json`
- Replace handoff: `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review-handoff.md`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Exact tracked scope: seven `M 100644` paths
- Forbidden: every production/test/generator/freeze artifact/spec path, starter-pack, benchmark, network, push, host/Home, real Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 5 values `C3_REVIEWED_COMMIT`, `C3_REVIEWED_TREE`, `C3_RUNTIME_CLOSURE_DIGEST`, `C3_ARTIFACT_SET_DIGEST`, `C3_CLI_BLOB_OID`, `C3_CLI_RAW_SHA256`, `C3_HELPER_BLOB_OID`, `C3_HELPER_RAW_SHA256`, `C3_FULL_FQN_COUNT`, `C3_FULL_FQN_LIST_SHA256`, `C3_FULL_SKIP_COUNT`, `C3_FULL_SKIP_FQN_LIST_SHA256`, `C3_REVIEW_PACKET_PATH`, `C3_FULL_FQN_PACKET_RELATIVE_PATH`, `C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH`, `C3_FQN_LIST_FORMAT_VERSION`, and the reviewed C1/C2 identity fields.
- Produces `C4_REVIEWED_COMMIT`, `C4_REVIEWED_TREE`, `C4_BINDING_RAW_SHA256`, `C4_MANIFEST_RAW_SHA256`, `C4_RECEIPT_RAW_SHA256`, `C4_HANDOFF_RAW_SHA256`, `C4_EVIDENCE_SET_DIGEST`, `C4_CLONE_TREE`, `C4_REPLAY_FQN_COUNT`, `C4_REPLAY_FQN_LIST_SHA256`, `C4_REPLAY_SKIP_COUNT`, `C4_REPLAY_SKIP_FQN_LIST_SHA256`, `C4_REVIEW_PACKET_PATH`, `C4_SOURCE_FQN_PACKET_RELATIVE_PATH`, `C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH`, `C4_FQN_LIST_FORMAT_VERSION`, and `ROOT3_DIGEST`.

- [ ] **Step 1: Run the local-only negative preflight and create the detached clone**

Install/verify the common handoff helper, run `bind_reviewed_handoff C3 .superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-05-c3/R0/handoff.json`, and require clean `HEAD==C3_REVIEWED_COMMIT/TREE`. This authenticates the actual C3 packet/result before any inventory path is used. Record `git remote -v` without contacting it, then create a local clone:

```bash
c4_dir=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-06-c4/R0
mkdir -p "$c4_dir/raw"
c4_clone="$(mktemp -d -p "$c4_dir" clean-clone.XXXXXX)/repo"
git clone --no-local --no-hardlinks --no-checkout . "$c4_clone"
git -C "$c4_clone" checkout --detach "$C3_REVIEWED_COMMIT"
git -C "$c4_clone" remote remove origin
while IFS= read -r branch
do
  test -z "$branch" || git -C "$c4_clone" branch -D "$branch"
done < <(git -C "$c4_clone" branch --format='%(refname:short)')
test -z "$(git -C "$c4_clone" remote)"
test -z "$(git -C "$c4_clone" branch --format='%(refname)')"
test -z "$(git -C "$c4_clone" status --porcelain=v1)"
test "$(git -C "$c4_clone" rev-parse HEAD)" = "$C3_REVIEWED_COMMIT"
test "$(git -C "$c4_clone" rev-parse 'HEAD^{tree}')" = "$C3_REVIEWED_TREE"
```

Expected: a clean, detached, branchless, remote-free clone. Clone creation is local filesystem work only.

- [ ] **Step 2: Recompute source closure and run the dynamic clean-clone receipt**

Set `C4_REVIEW_PACKET_PATH=.agent-state/runs/20260814-stage-d-e4-task06-c4-r0/role-review/security`, `C4_SOURCE_FQN_PACKET_RELATIVE_PATH=evidence/source-full-fqns-v1.txt`, `C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH=evidence/source-skipped-fqns-v1.txt`, and `C4_FQN_LIST_FORMAT_VERSION=sorted-unique-unittest-fqn-v1`. Read only `C3_REVIEW_PACKET_PATH/C3_FULL_FQN_PACKET_RELATIVE_PATH` and `C3_REVIEW_PACKET_PATH/C3_FULL_SKIP_FQN_PACKET_RELATIVE_PATH` after authenticated packet/result/handoff validation. Reopen, hash, count, and validate exact format; require equality with all C3 digest/count/version fields. Copy those exact bytes, without normalization, to the two named C4 standard-packet files; reopen and require byte equality. No arbitrary task-local list is accepted.

Execute the exact C4 packet full-FQN file once from the clone. Parse exit 0, one `Ran C3_FULL_FQN_COUNT`, one success terminal, and exact C4 packet skipped-list equality; derive C4 counts and digests from the clone's own enumeration and require byte equality to C3.

Run the clone's independent verifier with all identities explicit:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
  "$c4_clone/docs/evidence/stage_d_e4_clean_source_verifier.py" generate \
  --repo "$c4_clone" \
  --freeze-commit "$C3_REVIEWED_COMMIT" \
  --freeze-tree "$C3_REVIEWED_TREE" \
  --scope-base-commit "$C2_REVIEWED_COMMIT" \
  --scope-base-tree "$C2_REVIEWED_TREE" \
  --baseline-commit "$C1_REVIEWED_COMMIT" \
  --baseline-tree "$C1_REVIEWED_TREE" \
  --full-fqn-list "$C4_REVIEW_PACKET_PATH/$C4_SOURCE_FQN_PACKET_RELATIVE_PATH" \
  --skip-fqn-list "$C4_REVIEW_PACKET_PATH/$C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH" \
  --binding-out "$c4_dir/binding.json" \
  --manifest-out "$c4_dir/manifest.json" \
  --receipt-out "$c4_dir/receipt.json" \
  >"$c4_dir/raw/generate-summary.json"
```

The CLI requires every flag. It recomputes exact owner 7/4, auxiliary 2 equality, staged18/final tree relationship, four artifacts, CLI/helper blobs, full FQN bytes, skip bytes, test exit, clean/detached/branch/remote facts, and exact zero external effects. Poisoning each identity independently must reject.

- [ ] **Step 3: Independently verify and replace only four evidence files**

From inside the clone, call:

```python
result = verify_evidence_package(
    Path.cwd(),
    binding_path=Path(binding),
    manifest_path=Path(manifest),
    receipt_path=Path(receipt),
    replay_receipt=True,
    freeze_commit=C3_REVIEWED_COMMIT,
    freeze_tree=C3_REVIEWED_TREE,
    scope_base_commit=C2_REVIEWED_COMMIT,
    scope_base_tree=C2_REVIEWED_TREE,
    baseline_commit=C1_REVIEWED_COMMIT,
    baseline_tree=C1_REVIEWED_TREE,
)
assert result == {
    "binding_verified": True,
    "source_manifest_verified": True,
    "test_receipt_verified": True,
}
```

Build the handoff Markdown with literal source pairs, raw evidence digests, operator CLI/helper blobs, dynamic FQN/skip identities, exact-zero effects, and the sentence `push_authorized=false`. Generate four `Update File` patches and apply them through `apply_patch`; require installed bytes equal the generated candidates.

- [ ] **Step 4a: Update root state and run the exact-seven candidate gates**

Update root3 through `apply_patch`. Require exact-seven `M 100644`, no production/test/artifact/generator/spec drift, compile the independent verifier, validate all three canonical JSON records, run strict root validators, full root-state self-check, byte caps, protected-zero, and `git diff --check`.

- [ ] **Step 4b: Commit exact seven**

```bash
git add -- \
  docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json \
  docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-review-handoff.md \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record operator-qualified local evidence"
```

Require sole parent `C3_REVIEWED_COMMIT`, exact subject/scope, clean tracked/index state, and byte-preserved source/artifacts.

- [ ] **Step 4c: Freeze and validate the C4 R0 packet**

Complete and validate `C4_REVIEW_PACKET_PATH` at high risk. Its two source inventory files are named evidence artifacts with actual raw SHA-256/count/version metadata.

- [ ] **Step 4d: Obtain the independent C4 verdict**

Obtain independent Source/Spec/Quality/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the C4 handoff**

Derive and validate Task 6 `handoff.json`, including `C4_REVIEW_PACKET_PATH`, both packet-relative source inventory paths, byte-derived counts/digests, and the unchanged format version. The exact next-authority sentence is: **reviewed C4 is eligible only to request a fresh Task 7 C5 one-push package; it does not authorize network access, push, host, Authority, model, Canary, Screen, or close.**

---

### Task 7: C5 — Publish the Exact Reviewed Source Once

**Files:**

- Replace evidence: `docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json`
- Create ignored only: action manifest/review, raw remote receipts, detached remote clone, object manifest, STOP record, and role-review packet below the Task 7 evidence directory
- Exact successful tracked scope: one `M 100644` evidence path
- Forbidden: root3, every production/test/spec/generator/other evidence/artifact path, force push, second push, host/Home, Authority/socket mutation, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 6 values, reviewed Task 5 operator blob identities, and fresh action values `C5_ACTION_ID`, `C5_EXPECTED_REMOTE_START_OID`, `C5_ACTION_MANIFEST_RAW_SHA256`, and `C5_ACTION_REVIEW_RAW_SHA256`.
- Produces `C5_PUSHED_COMMIT` and `C5_PUSHED_TREE` equal to `C4_REVIEWED_COMMIT/TREE`; then local unpushed `C5_REVIEW_COMMIT`, `C5_REVIEW_TREE`, `C5_REMOTE_REVIEW_BLOB_OID`, `C5_REMOTE_REVIEW_RAW_SHA256`, `C5_OBJECT_MANIFEST_RAW_SHA256`, and `C5_REMOTE_AFTER_OID`.

- [ ] **Step 1a: Validate C4 and the closed publication target**

Run `bind_reviewed_handoff C4` and `bind_reviewed_handoff C3` against their canonical handoffs. Require clean `HEAD==C4_REVIEWED_COMMIT/TREE`, configured remote name `origin`, URL exactly `ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git`, and ref exactly `refs/heads/main`.

- [ ] **Step 1b: Build the one-use publication manifest**

An operator supplies the expected current remote OID. Build canonical `stage_d_e4_c5_publication_action_v1` with exact fields:

```python
C5_ACTION_FIELDS = (
    "record_type", "schema_version", "action_id", "source_commit_oid",
    "source_tree_oid", "cli_git_blob_oid", "cli_raw_sha256",
    "helper_git_blob_oid", "helper_raw_sha256", "remote_name", "remote_url",
    "remote_ref", "expected_remote_start_oid", "force", "push_cap",
    "argv", "cwd", "allowed_effect_classes", "expires_at_utc", "self_digest",
)
```

Values are schema 1, `force=False`, `push_cap=1`, argv exactly `["git","push","--no-force","origin","C4_REVIEWED_COMMIT:refs/heads/main"]` with the resolved commit string in place of the field name, canonical repository cwd, and allowed effects exactly `["remote_read","git_push","remote_clone_read"]`.

- [ ] **Step 1c: Freeze and validate the C5 action packet**

Freeze `.agent-state/runs/20260814-stage-d-e4-task07-c5-action/role-review/publication` and validate it at high risk.

- [ ] **Step 1d: Obtain the independent C5 action verdict**

Obtain independent Source/Remote/Command/Security PASS `0/0/0`. Its one-use review binds actual manifest bytes, source commit/tree, CLI/helper blobs, URL/ref/start, argv/cwd, effects, expiry, and action id. No network command runs before this PASS.

- [ ] **Step 2: Revalidate the start and execute one non-force push**

```bash
c5_dir=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-07-c5/R0
mkdir -p "$c5_dir/raw"
remote_line="$(git ls-remote --heads origin refs/heads/main)"
test "$(printf '%s\n' "$remote_line" | wc -l)" -eq 1
remote_start="${remote_line%%[[:space:]]*}"
test "$remote_start" = "$C5_EXPECTED_REMOTE_START_OID"
git merge-base --is-ancestor "$remote_start" "$C4_REVIEWED_COMMIT"
set +e
git push --no-force origin "$C4_REVIEWED_COMMIT:refs/heads/main" >"$c5_dir/raw/push.stdout" 2>"$c5_dir/raw/push.stderr"
push_exit=$?
set -e
printf '%s\n' "$push_exit" >"$c5_dir/raw/push.exit"
```

This is the only push invocation. Never retry, force, amend, or push the later evidence child. On nonzero exit or ambiguous tip, write canonical ignored STOP with the action/review/push receipts, perform read-only observation only if the action package permits it, and block C6.

- [ ] **Step 3: Verify the remote tip and exact object set**

On exit 0, run exactly one post-push `ls-remote`, require the sole OID equals `C4_REVIEWED_COMMIT`, and set `C5_PUSHED_COMMIT/TREE` to the C4 pair. Clone the exact remote/ref into a fresh directory, detach, remove remote and branches, and require clean/branchless/remote-free.

Re-run C4 package verification with explicit C1/C2/C3 identities. Build the object manifest from:

```bash
git -C "$remote_clone" rev-list --objects \
  "$C5_EXPECTED_REMOTE_START_OID..$C5_PUSHED_COMMIT" >"$c5_dir/raw/rev-list.txt"
```

For every unique row record `oid NUL type NUL size NUL path LF`, sort raw rows bytewise, reject duplicate OIDs/paths, and hash the result. Record the derived object count and `git rev-list --count` result; neither count is guessed in this plan.

- [ ] **Step 4a: Build and install the one tracked remote receipt**

Build canonical `stage_d_e4_remote_source_review_v1` binding action/review bytes, URL/ref, expected and observed OIDs, pushed commit/tree, C4 evidence, C3 source/artifacts, CLI/helper blobs, fast-forward proof, object-manifest digest/count, commit count, fresh-clone verification, `force_push=false`, `push_count=1`, PASS findings `0/0/0`, and all non-publication effect counters zero. On success `mandatory_stop=true` means no further publication action.

Replace only `docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json` through `apply_patch`, validate canonical bytes, and require one raw diff line with both modes `100644`, two distinct lowercase 40-hex object ids, status `M`, one tab, and that exact path.

- [ ] **Step 4b: Commit the exact-one evidence child locally**

```bash
git add -- docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json
git commit -m "docs(stage-d): record operator-qualified publication"
```

Require sole parent `C5_PUSHED_COMMIT`, exact-one scope, exact subject, clean tracked/index state, and do not push this child.

- [ ] **Step 4c: Freeze and validate the C5 result packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task07-c5-r0/role-review/security` at high risk.

- [ ] **Step 4d: Obtain the independent C5 result verdict**

Obtain independent Remote/Source/Quality/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the C5 handoff**

Derive and validate Task 7 `handoff.json`. The exact next-authority sentence is: **only reviewed C5 authorizes Task 8 C6 read-only detached replay; it does not authorize another push or any host/live action.**

---

### Task 8: C6 — Replay the Pushed Bytes Without Remote Access

**Files:**

- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: local clone, exact FQN lists, full/security/compile/provenance logs, hashes, and review packet
- Exact tracked scope: three `M 100644` root-state paths
- Forbidden: all production/tests/specs/evidence/artifacts/generators, starter-pack, benchmark, network, push, host/Home, Authority/socket, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes authenticated Task 7 values `C5_PUSHED_COMMIT`, `C5_PUSHED_TREE`, `C5_REVIEW_COMMIT`, `C5_REVIEW_TREE`, `C5_REMOTE_REVIEW_RAW_SHA256`, `C5_OBJECT_MANIFEST_RAW_SHA256`, `C5_REMOTE_AFTER_OID`; authenticated C4 fields `C4_REVIEW_PACKET_PATH`, `C4_SOURCE_FQN_PACKET_RELATIVE_PATH`, `C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH`, `C4_FQN_LIST_FORMAT_VERSION`, counts and digests; and the matching C3 source/inventory identities.
- Produces `C6_REVIEWED_COMMIT`, `C6_REVIEWED_TREE`, `C6_REPLAY_FQN_COUNT`, `C6_REPLAY_FQN_LIST_SHA256`, `C6_REPLAY_SKIP_COUNT`, `C6_REPLAY_SKIP_FQN_LIST_SHA256`, `C6_PROVENANCE_DIGEST`, and `ROOT3_DIGEST`.

- [ ] **Step 1: Prove the pushed/review child relation and create a remote-free clone**

Install/verify the common handoff helper; run `bind_reviewed_handoff C5`, `bind_reviewed_handoff C4`, and `bind_reviewed_handoff C3` against their canonical handoffs. Require `HEAD==C5_REVIEW_COMMIT`, its sole parent equals `C5_PUSHED_COMMIT`, its raw diff is exact-one remote review evidence, and `C5_PUSHED_TREE==C4_REVIEWED_TREE`. The C4/C3 actual packet/result bytes must authenticate before either inventory path is read.

Clone locally from the shared object database with `--no-local --no-hardlinks --no-checkout`, detach at `C5_PUSHED_COMMIT`, remove origin and every branch, and require zero remotes, zero branches, clean status, exact pushed tree. Capture all commands; no `fetch`, `ls-remote`, or other network command is allowed.

- [ ] **Step 2: Run full, security, compile, and provenance gates**

Reopen `C4_REVIEW_PACKET_PATH/C4_SOURCE_FQN_PACKET_RELATIVE_PATH` and `C4_REVIEW_PACKET_PATH/C4_SOURCE_SKIP_FQN_PACKET_RELATIVE_PATH`; require exact format version, raw digests/counts, and byte equality to the authenticated C3 packet files. Enumerate sorted unique FQNs in the clone and require exact byte/count equality with that C4 packet full list. Execute that exact packet list once and parse exit 0, one `Ran C6_REPLAY_FQN_COUNT`, one success terminal, and exact C4 packet skipped-list bytes.

Run freshly enumerated security FQNs from `test_external_execution_lock`, `test_formal_hard_deny`, `test_stage_d_security_regressions`, and `test_e4_phase_security_mutations`; require exit 0 and literal derived count. Compile all Python paths found below `tools/ghb_phase1b`, `docs/evidence`, and `docs/superpowers/scripts`.

Independently recompute C1 baseline, C3 source/artifact closure, C4 evidence package, C5 pushed tree, C5 evidence-child exact-one relation, remote receipt canonical bytes, object-manifest digest, CLI/helper blobs, and exact-zero effects. The C5 evidence says what was remotely observed; C6 performs no remote observation.

- [ ] **Step 3a: Update root state and run the exact-three candidate gates**

Update root3 by `apply_patch` to name pushed and evidence-child pairs separately and keep install/Authority/live actions blocked. Run strict root validators, full root-state self-check, byte caps, exact-three/protected-zero, `git diff --check`, and clean index.

- [ ] **Step 3b: Commit exact three**

```bash
git add -- findings.md progress.md task_plan.md
git commit -m "docs(stage-d): hand off pushed operator source"
```

Require sole parent `C5_REVIEW_COMMIT`, exact subject/scope, zero executable/evidence/artifact drift, and clean tracked/index state.

- [ ] **Step 3c: Freeze and validate the C6 R0 packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task08-c6-r0/role-review/source-readiness` at high risk.

- [ ] **Step 3d: Obtain the independent C6 verdict**

Obtain independent Source/Provenance/Quality PASS `0/0/0`.

- [ ] **Step 3e: Derive and validate the C6 handoff**

Derive and validate Task 8 `handoff.json`. The exact next-authority sentence is: **only reviewed C6 authorizes Task 9 C7 construction of a tracked immutable operator handoff using read-only host facts; install and all Authority/live actions remain blocked.**

---

### Task 9: C7 — Freeze the Immutable Deployment and Operator Handoff

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task12-operator-handoff.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: exact27 release packet, exact21 host binding, read-only host transcripts, negative matrix, checksums, and review packet
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network, push, host/Home mutation, file install, Authority/socket connection, provider/model, Canary, Screen, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 8 values, pushed/source/evidence identities from C3–C5, and operator-supplied read-only facts `C7_FIXED_ROOT`, `C7_REPOSITORY_UID`, `C7_REPOSITORY_GID`, `C7_AUTHORITY_SOCKET_PATH`, `C7_SOCKET_OWNER_UID`, `C7_SOCKET_OWNER_GID`, `C7_EXPECTED_PEER_UID`, `C7_EXPECTED_PEER_GID`, `C7_AUTHORITY_CONTRACT_DIGEST`, `C7_LOCK_BEFORE_REVISION`, and `C7_LOCK_BEFORE_SELF_DIGEST`.
- Produces `C7_REVIEWED_COMMIT`, `C7_REVIEWED_TREE`, `C7_OPERATOR_HANDOFF_BLOB_OID`, `C7_OPERATOR_HANDOFF_RAW_SHA256`, `C7_TASK12_PACKET_PATH`, `C7_TASK12_PACKET_RAW_SHA256`, `C7_TASK12_PACKET_SELF_DIGEST`, `C7_HOST_BINDING_PATH`, `C7_HOST_BINDING_RAW_SHA256`, `C7_HOST_BINDING_SELF_DIGEST`, `C7_CLI_BLOB_OID`, `C7_CLI_RAW_SHA256`, `C7_HELPER_BLOB_OID`, `C7_HELPER_RAW_SHA256`, `C7_FIXED_ROOT`, `C7_REPOSITORY_UID`, `C7_REPOSITORY_GID`, `C7_AUTHORITY_SOCKET_PATH`, `C7_HOST_FACTS_DIGEST`, `C7_SHA256SUMS_RAW_SHA256`, `C7_SUDO_PATH`, `C7_SUDO_RAW_SHA256`, `C7_SUDO_OWNER_UID`, `C7_SUDO_OWNER_GID`, `C7_SUDO_MODE`, `C7_PYTHON_PATH`, `C7_PYTHON_RAW_SHA256`, `C7_PYTHON_OWNER_UID`, `C7_PYTHON_OWNER_GID`, `C7_PYTHON_MODE`, and `ROOT3_DIGEST`.

- [ ] **Step 1: Validate C6 and acquire stable host facts without mutation**

Run `bind_reviewed_handoff C6`, `bind_reviewed_handoff C5`, `bind_reviewed_handoff C4`, and `bind_reviewed_handoff C3` against their canonical handoffs; require `HEAD==C6_REVIEWED_COMMIT/TREE`, clean tracked/index state, and exact-three parent relation to the unpushed C5 evidence child.

Read-only `lstat`, held-descriptor `fstat`, `git rev-parse`, and Unix-socket metadata probes require: canonical absolute nonsymlink repository/fixed-root paths; repository not group/world writable; fixed-root directory mode 0700; stable device/inode/UID/GID; socket a nonsymlink Unix socket mode 0660 with named owner/group; exact expected peer UID/GID; and byte-stable contract/lock records. Repeat all probes after packet construction and require byte equality. Do not connect to the socket or create a file.

Also resolve exact `/usr/bin/sudo` and `/usr/bin/python3` without PATH lookup. Each `realpath` equals the literal input path; each is a nonsymlink regular single-link root-owned/root-group-owned file; sudo mode is exact `04755`, Python mode exact `0755`; and their actual raw SHA-256 values are frozen as the named C7 fields. No alternate executable, wrapper, environment lookup, relative path, `which`, or `execvp` is accepted.

Missing, secret-bearing, mutable, or ambiguous facts stop before tracked edits. Store only non-secret normalized values and their canonical digest.

- [ ] **Step 2: Rebuild the production exact27 release packet and exact21 host binding**

In a detached checkout of `C5_PUSHED_COMMIT`, use held repository/fixed-root descriptors plus the live socket metadata to call `_rebuild_task12_host_binding`; require exact `_TASK12_HOST_FIELDS`, 21 fields, canonical compact UTF-8 bytes, and `_validate_task12_host_binding` equality.

Construct the exact `_TASK12_PACKET_FIELDS` 27-field `stage_d_e4_task12_release_packet_v1` from pushed Git objects, C3 artifacts, C4 evidence, C5 review, host-binding self digest, fixed-root/socket facts, Authority contract, and pre-lock state. Compute only `self_digest` last with `_execution_state_digest`. Require `_validate_task12_release_packet(value, canonical_bytes=payload)==value`.

The ignored directory is `.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-09-c7/R0`; `C7_TASK12_PACKET_PATH` and `C7_HOST_BINDING_PATH` are the absolute canonical paths to its first two files. Its filenames are exactly:

```text
task12-release-packet.json
e4-task12-host-binding.json
SHA256SUMS
host-probes-before.json
host-probes-after.json
```

`SHA256SUMS` covers exactly these four payload basenames, in this order, and never covers itself:

```text
task12-release-packet.json
e4-task12-host-binding.json
host-probes-before.json
host-probes-after.json
```

Its bytes are exactly four rows of `64 lowercase hex + two ASCII spaces + basename + LF`, including one final LF and no blank/extra row. Parse with regex `(?:[0-9a-f]{64}  (?:task12-release-packet\.json|e4-task12-host-binding\.json|host-probes-before\.json|host-probes-after\.json)\n){4}` and separately require the basename tuple above. `SHA256SUMS` is excluded from its contents and has its own `C7_SHA256SUMS_RAW_SHA256` in the review packet, tracked operator handoff, and authenticated task handoff. A second independent raw-Git reconstruction must reproduce every packet leaf, both canonical byte streams, all four payload digests, and the separate checksum-file digest.

- [ ] **Step 3: Create the closed tracked operator handoff**

Create canonical compact JSON without trailing LF and this exact field set:

```python
C7_OPERATOR_HANDOFF_FIELDS = (
    "record_type", "schema_version", "c6_reviewed_commit_oid",
    "c6_reviewed_tree_oid", "pushed_commit_oid", "pushed_tree_oid",
    "source_runtime_digest", "c4_evidence_set_digest",
    "c5_remote_review_raw_sha256", "cli_path", "cli_git_blob_oid",
    "cli_raw_sha256", "helper_path", "helper_git_blob_oid",
    "helper_raw_sha256", "task12_packet_raw_sha256",
    "task12_packet_self_digest", "task12_host_binding_raw_sha256",
    "task12_host_binding_self_digest", "approved_fixed_root",
    "repository_uid", "repository_gid", "authority_socket_path",
    "socket_owner_uid", "socket_owner_gid", "expected_peer_uid",
    "expected_peer_gid", "authority_contract_digest",
    "lock_before_revision", "lock_before_self_digest",
    "sha256sums_raw_sha256", "sudo_path", "sudo_raw_sha256",
    "sudo_owner_uid", "sudo_owner_gid", "sudo_mode", "python_path",
    "python_raw_sha256", "python_owner_uid", "python_owner_gid", "python_mode",
    "installed_file_contract", "future_release_action_id",
    "future_canary_action_id", "future_canary_permit_digest",
    "future_screen_action_id", "future_screen_permit_digest",
    "future_close_action_id", "self_digest",
)
INSTALLED_FILE_FIELDS = (
    "role", "destination", "raw_sha256", "owner_uid", "owner_gid", "mode",
)
```

`record_type="stage_d_e4_task12_operator_handoff_v1"`, schema 1. `cli_path` and `helper_path` are the fixed repository paths. `installed_file_contract` is an ordered four-entry array for:

```text
task12_packet -> `approved_fixed_root` joined with `task12-release-packet.json`, mode 0600
fixed_root_pin -> /etc/ghb-stage-d/e4-fixed-root, mode 0444
packet_digest_pin -> /etc/ghb-stage-d/completion-authority.task12-packet-digest, mode 0444
host_binding -> /etc/ghb-stage-d/e4-task12-host-binding.json, mode 0444
```

Each entry freezes exact bytes/digest/UID/GID from the reviewed host procedure; the two pin payloads each have one LF. `sudo_path` and `python_path` are exactly `/usr/bin/sudo` and `/usr/bin/python3`; all identity fields equal the Step 1 probes. All six `future_*` fields are exactly null. The handoff grants no install, release, permit, action, model call, or close authority.

- [ ] **Step 4a: Run the C7 negative matrix and focused parser**

Mutate independently every field, raw source blob, packet/host byte, installed-file destination/mode/owner, host probe, Git relation, canonical encoding, self digest, future-null field, sudo/Python path/raw identity/owner/mode, each checksum payload row, row order/separator/final LF, checksum self-inclusion, and separate checksum-file digest. Each mutation must reject before any host/Authority/socket effect. Run these exact Task12 packet/CLI shape tests:

```bash
C7_RAW_DIR=.superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-09-c7/R0/raw
mkdir -p "$C7_RAW_DIR"
c7_fqns=(
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_schema_version_requires_exact_builtin_int
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_and_root_binding_share_one_held_descriptor
  tools.ghb_phase1b.tests.test_authority_deployment_cli.AuthorityDeploymentCliTests.test_e4_initial_release_cli_is_the_only_noninjectable_release_surface
)
set +e
python3 -m unittest -v "${c7_fqns[@]}" >"$C7_RAW_DIR/packet-negative.log" 2>&1
c7_test_exit=$?
set -e
printf '%s\n' "$c7_test_exit" >"$C7_RAW_DIR/packet-negative.exit"
```

The parser requires exit 0, exactly one `Ran 4`, exactly one `OK`, no FAIL/ERROR/skip header, and every FQN in verbose output. Compile the involved deployment/CLI modules.

- [ ] **Step 4b: Install the handoff and run exact-four candidate gates**

Apply the handoff through `apply_patch`, update root3, and run strict root validators, full root-state self-check, byte caps, exact-four/protected-zero, `git diff --check`, canonical parser, duplicate-key rejection, and exact-zero effects.

- [ ] **Step 4c: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task12-operator-handoff.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): freeze e4 operator deployment handoff"
```

Require sole parent `C6_REVIEWED_COMMIT`, exact subject/scope, source and CLI/helper blobs preserved, and clean tracked/index state.

- [ ] **Step 4d: Freeze and validate the C7 R0 packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task09-c7-r0/role-review/security` at high risk.

- [ ] **Step 4e: Obtain the independent C7 verdict**

Obtain independent Host/Packet/Source/Operator/Security PASS `0/0/0`.

- [ ] **Step 4f: Derive and validate the C7 handoff**

Derive and validate Task 9 `handoff.json`. The exact next-authority sentence is: **reviewed C7 is eligible only to request a fresh Task 10 C8 exact-install-and-initial-release package; it grants no host write, Authority transition, permit, model call, Canary, Screen, or close action.**

---

### Task 10: C8 — Install the Reviewed Files and Publish Initial Locked State

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task12-authority-release.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Host writes, only after action review: the four destinations frozen in C7
- Create ignored only: C8 action package/review, install program/manifest, initial-release result, raw logs, snapshots, STOP, and review packet
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network, push, any fifth host path, source repair, provider/model, Canary, Screen, close, deletion outside atomic installer replacement semantics

**Interfaces:**

- Consumes reviewed Task 9 through `bind_reviewed_handoff C7`, including exact Task12 packet/host-binding/checksum bytes and the approved `/usr/bin/sudo` and `/usr/bin/python3` identities.
- Derives before any write from the validated action package: `C8_ACTION_ID`, `C8_ACTION_MANIFEST`, `C8_ACTION_MANIFEST_RAW_SHA256`, `C8_ACTION_REVIEW`, `C8_ACTION_REVIEW_RAW_SHA256`, `C8_ACTION_ENVELOPE`, `C8_ACTION_ENVELOPE_RAW_SHA256`, `C8_REVIEWER_RESULT_RAW_SHA256`, `C8_INSTALL_PROGRAM`, `C8_INSTALL_PROGRAM_RAW_SHA256`, `C8_INSTALL_ARGV`, and `C8_RESULT_ROOT`.
- Produces `C8_REVIEWED_COMMIT`, `C8_REVIEWED_TREE`, `C8_RELEASE_BLOB_OID`, `C8_RELEASE_RAW_SHA256`, `C8_ACTIVE_STATE_SELF_DIGEST`, `C8_AUTHORITY_HEAD`, `C8_CANARY_LEDGER_HEAD`, `C8_CANARY_LEDGER_SELF_DIGEST`, `C8_SCREEN_LEDGER_HEAD`, `C8_SCREEN_LEDGER_SELF_DIGEST`, `C8_INSTALLED_FILE_SET_DIGEST`, and `ROOT3_DIGEST`.

The C8 action is a separate closed one-use package. Its canonical records and nested fields are exact:

```python
C8_INSTALL_FILE_FIELDS = (
    "role", "source_path", "destination_path", "source_raw_sha256",
    "expected_before_raw_sha256", "owner_uid", "owner_gid", "mode",
)
C8_INSTALL_RECEIPT_FIELDS = (
    "role", "destination_path", "raw_sha256", "owner_uid", "owner_gid", "mode",
)
C8_STATE_SNAPSHOT_FIELDS = (
    "authority_state_raw_sha256", "authority_head", "authority_status",
    "canary_ledger_raw_sha256", "canary_ledger_head", "canary_phase_state",
    "canary_checkpoint", "canary_counted_calls", "screen_ledger_raw_sha256",
    "screen_ledger_head", "screen_phase_state", "screen_checkpoint",
    "screen_counted_calls", "generation_call_count",
)
C8_EFFECT_FIELDS = (
    "effect_index", "effect_class", "role", "target_path",
    "before_raw_sha256", "after_raw_sha256", "previous_head", "new_head",
    "owner_uid", "owner_gid", "mode",
)
C8_FAILURE_FIELDS = (
    "failure_class", "failure_code", "message_digest", "failed_effect_index",
    "safe_to_observe_only",
)
C8_INSTALL_MANIFEST_FIELDS = (
    "record_type", "schema_version", "action_id", "source_commit_oid",
    "source_tree_oid", "cli_path", "cli_git_blob_oid", "cli_raw_sha256",
    "helper_path", "helper_git_blob_oid", "helper_raw_sha256",
    "c7_handoff_raw_sha256", "task12_packet_path",
    "task12_packet_raw_sha256", "host_binding_path",
    "host_binding_raw_sha256", "install_files", "fixed_root",
    "authority_socket_path", "repository_uid", "repository_gid",
    "sudo_executable", "sudo_raw_sha256", "sudo_owner_uid",
    "sudo_owner_gid", "sudo_mode", "python_executable",
    "python_raw_sha256", "python_owner_uid", "python_owner_gid",
    "python_mode", "install_program_path", "install_program_raw_sha256",
    "privileged_bootstrap", "privileged_bootstrap_raw_sha256",
    "install_argv", "release_argv", "cwd", "allowed_effect_classes",
    "result_root", "journal_contract", "expected_before_state",
    "expires_at_utc", "replay_identity", "self_digest",
)
C8_ACTION_REVIEW_FIELDS = (
    "record_type", "schema_version", "review_id", "review_packet_path",
    "review_packet_raw_sha256", "reviewer_result_path",
    "reviewer_result_raw_sha256", "manifest_path", "manifest_raw_sha256",
    "execution_binding_digest", "required_dimension_verdicts",
    "critical_findings", "high_findings", "medium_findings", "decision",
    "one_use", "issued_at_utc", "not_after_utc",
    "reviewer_identity_digest", "self_digest",
)
C8_ACTION_ENVELOPE_FIELDS = (
    "record_type", "schema_version", "envelope_id", "manifest_path",
    "manifest_raw_sha256", "review_path", "review_raw_sha256",
    "reviewer_result_path", "reviewer_result_raw_sha256",
    "execution_binding_digest", "one_use_token_digest", "self_digest",
)
C8_SUCCESS_RESULT_FIELDS = (
    "record_type", "schema_version", "action_id", "status", "exit_code",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "reviewer_result_raw_sha256", "execution_binding_digest",
    "before_state", "after_state", "effects", "installed_files",
    "installed_file_set_digest", "release_result_raw_sha256",
    "journal_head_raw_sha256", "mandatory_stop", "self_digest",
)
C8_STOP_RESULT_FIELDS = (
    "record_type", "schema_version", "action_id", "status", "exit_code",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "reviewer_result_raw_sha256", "execution_binding_digest",
    "before_state", "observed_state", "completed_effects", "failure",
    "journal_head_raw_sha256", "retry_permitted", "mandatory_stop",
    "self_digest",
)
C8_ALLOWED_EFFECT_CLASSES = (
    "host_install", "authority_initial_release", "result_journal_write",
)
C8_SUCCESS_EFFECT_SEQUENCE = (
    "host_install:task12_packet", "host_install:fixed_root_pin",
    "host_install:packet_digest_pin", "host_install:host_binding",
    "authority_initial_release:active_state", "result_journal_write:terminal",
)
C8_EXECUTION_BINDING_FIELDS = C8_INSTALL_MANIFEST_FIELDS[2:-1]
C8_ACTION_PACKAGE_FIELDS = (
    "manifest_path", "manifest_raw_bytes", "manifest", "review_path",
    "review_raw_bytes", "review", "reviewer_result_raw_bytes",
    "envelope_path", "envelope_raw_bytes", "envelope",
    "install_program_path", "install_program_raw_bytes",
    "install_program_raw_sha256", "execution_binding_digest",
)
```

`expected_before_raw_sha256` is null only when that reviewed destination must be absent; otherwise it is an exact SHA-256 digest. Head fields in a host-install effect are null; owner/group/mode in the Authority/result-journal effects are null. All other fields are non-null exact built-in values. The four install roles are exactly `task12_packet`, `fixed_root_pin`, `packet_digest_pin`, `host_binding` in that order. `journal_contract` is the CO exact 0700/0600 no-replace contract with result names `c8-success-v1.json` and `c8-stop-v1.json`.

The implementation uses frozen slots dataclasses `C8InstallFile`, `C8InstallReceipt`, `C8StateSnapshot`, `C8Effect`, `C8Failure`, `C8InstallManifest`, `C8ActionReview`, `C8ActionEnvelope`, `C8SuccessResult`, `C8StopResult`, and `C8ActionPackage`; their field order is the matching tuple above and nested arrays are tuples. `C8ActionPackage.install_program_raw_bytes` is the one descriptor-relative read retained by the parent. These literal kind rows are one-for-one with those field tuples; import time asserts every row length and every dataclass field sequence. They drive the only canonical parser path, so no caller can supply a schema, constructor or open mapping.

```python
@dataclasses.dataclass(frozen=True, slots=True)
class C8ActionPackage:
    manifest_path: Path
    manifest_raw_bytes: bytes
    manifest: C8InstallManifest
    review_path: Path
    review_raw_bytes: bytes
    review: C8ActionReview
    reviewer_result_raw_bytes: bytes
    envelope_path: Path
    envelope_raw_bytes: bytes
    envelope: C8ActionEnvelope
    install_program_path: Path
    install_program_raw_bytes: bytes
    install_program_raw_sha256: str
    execution_binding_digest: str
```

```python
import dataclasses
import hashlib
import os
from pathlib import Path
import re

C8_REVIEW_DIMENSION_FIELDS = ("dimension", "verdict")
C8_FIELD_KINDS = {
    "install_file": (
        "str", "path", "path", "digest", "optional_digest", "int", "int", "int",
    ),
    "install_receipt": ("str", "path", "digest", "int", "int", "int"),
    "state_snapshot": (
        "digest", "digest", "str", "digest", "digest", "str", "str", "int",
        "digest", "digest", "str", "str", "int", "int",
    ),
    "effect": (
        "int", "str", "str", "path", "optional_digest", "digest",
        "optional_digest", "optional_digest", "optional_int", "optional_int",
        "optional_int",
    ),
    "failure": ("str", "str", "digest", "optional_int", "bool"),
    "manifest": (
        "str", "int", "id", "oid", "oid", "path", "oid", "digest", "path",
        "oid", "digest", "digest", "path", "digest", "path", "digest",
        "install_file_tuple", "path", "path", "int", "int", "path", "digest",
        "int", "int", "int", "path", "digest", "int", "int", "int", "path",
        "digest", "source", "digest", "install_argv", "str_tuple", "path", "str_tuple", "path",
        "journal_contract", "state_snapshot", "utc", "id", "digest",
    ),
    "review": (
        "str", "int", "id", "path", "digest", "path", "digest", "path",
        "digest", "digest", "dimension_tuple", "int", "int", "int", "str",
        "bool", "utc", "utc", "digest", "digest",
    ),
    "envelope": (
        "str", "int", "id", "path", "digest", "path", "digest", "path",
        "digest", "digest", "digest", "digest",
    ),
    "success": (
        "str", "int", "id", "str", "int", "digest", "digest", "digest",
        "digest", "digest", "state_snapshot", "state_snapshot", "effect_tuple",
        "install_receipt_tuple", "digest", "digest", "digest", "bool", "digest",
    ),
    "stop": (
        "str", "int", "id", "str", "int", "digest", "digest", "digest",
        "digest", "digest", "state_snapshot", "state_snapshot", "effect_tuple",
        "failure", "digest", "bool", "bool", "digest",
    ),
}
C8_RECORD_SCHEMAS = {
    "manifest": (
        C8_INSTALL_MANIFEST_FIELDS, C8InstallManifest,
        "stage_d_e4_c8_install_manifest_v1",
    ),
    "review": (
        C8_ACTION_REVIEW_FIELDS, C8ActionReview,
        "stage_d_e4_c8_action_review_v1",
    ),
    "envelope": (
        C8_ACTION_ENVELOPE_FIELDS, C8ActionEnvelope,
        "stage_d_e4_c8_action_envelope_v1",
    ),
    "success": (
        C8_SUCCESS_RESULT_FIELDS, C8SuccessResult,
        "stage_d_e4_c8_success_result_v1",
    ),
    "stop": (
        C8_STOP_RESULT_FIELDS, C8StopResult,
        "stage_d_e4_c8_stop_result_v1",
    ),
}
C8_NESTED_SCHEMAS = {
    "install_file": (C8_INSTALL_FILE_FIELDS, C8InstallFile),
    "install_receipt": (C8_INSTALL_RECEIPT_FIELDS, C8InstallReceipt),
    "state_snapshot": (C8_STATE_SNAPSHOT_FIELDS, C8StateSnapshot),
    "effect": (C8_EFFECT_FIELDS, C8Effect),
    "failure": (C8_FAILURE_FIELDS, C8Failure),
}

def _c8_safe_string(value: object) -> str:
    if type(value) is not str or not value or re.search(r"[\x00-\x1f\x7f]", value):
        raise OperatorError("invalid C8 string")
    return value

def _c8_source_string(value: object) -> str:
    if type(value) is not str or not value or "\x00" in value or "\r" in value:
        raise OperatorError("invalid C8 source literal")
    if len(value.encode("utf-8")) > 65_536 or not value.endswith("\n"):
        raise OperatorError("invalid C8 source literal size/ending")
    return value

def _c8_convert(kind: str, value: object) -> object:
    if kind == "str":
        return _c8_safe_string(value)
    if kind == "source":
        return _c8_source_string(value)
    if kind == "path":
        raw = _c8_safe_string(value)
        path = Path(raw)
        if not path.is_absolute() or os.path.normpath(raw) != raw:
            raise OperatorError("invalid C8 path")
        return path
    if kind == "digest":
        if type(value) is not str or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
            raise OperatorError("invalid C8 digest")
        return value
    if kind == "optional_digest":
        return None if value is None else _c8_convert("digest", value)
    if kind == "oid":
        if type(value) is not str or re.fullmatch(r"[0-9a-f]{40}", value) is None:
            raise OperatorError("invalid C8 object id")
        return value
    if kind == "int":
        if type(value) is not int or value < 0:
            raise OperatorError("invalid C8 integer")
        return value
    if kind == "optional_int":
        return None if value is None else _c8_convert("int", value)
    if kind == "bool":
        if type(value) is not bool:
            raise OperatorError("invalid C8 boolean")
        return value
    if kind == "id":
        raw = _c8_safe_string(value)
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}", raw) is None:
            raise OperatorError("invalid C8 identifier")
        return raw
    if kind == "utc":
        raw = _c8_safe_string(value)
        parse_operator_utc(raw)
        return raw
    if kind == "str_tuple":
        if type(value) is not list:
            raise OperatorError("invalid C8 string tuple")
        return tuple(_c8_convert("str", item) for item in value)
    if kind == "install_argv":
        if type(value) is not list or len(value) != 6:
            raise OperatorError("invalid C8 install argv")
        prefix = tuple(_c8_convert("str", item) for item in value[:5])
        source = _c8_convert("source", value[5])
        return prefix + (source,)
    if kind == "dimension_tuple":
        if type(value) is not list:
            raise OperatorError("invalid C8 dimension tuple")
        rows = []
        for row in value:
            if type(row) is not dict or set(row) != set(C8_REVIEW_DIMENSION_FIELDS):
                raise OperatorError("invalid C8 dimension row")
            rows.append((_c8_safe_string(row["dimension"]), _c8_safe_string(row["verdict"])))
        return tuple(rows)
    if kind == "journal_contract":
        return _parse_c8_nested("journal_contract", value)
    if kind in C8_NESTED_SCHEMAS:
        return _parse_c8_nested(kind, value)
    if kind.endswith("_tuple"):
        nested_kind = kind.removesuffix("_tuple")
        if type(value) is not list:
            raise OperatorError("invalid C8 nested tuple")
        return tuple(_parse_c8_nested(nested_kind, item) for item in value)
    raise OperatorError("unknown C8 field kind")

def _parse_c8_nested(kind: str, value: object) -> object:
    if kind == "journal_contract":
        fields = JOURNAL_CONTRACT_FIELDS
        constructor = JournalContract
        kinds = ("str", "str", "str", "str", "int", "int")
    else:
        fields, constructor = C8_NESTED_SCHEMAS[kind]
        kinds = C8_FIELD_KINDS[kind]
    if type(value) is not dict or set(value) != set(fields) or len(value) != len(fields):
        raise OperatorError("invalid C8 nested schema")
    parsed = {name: _c8_convert(field_kind, value[name]) for name, field_kind in zip(fields, kinds, strict=True)}
    result = constructor(**parsed)
    if tuple(field.name for field in dataclasses.fields(result)) != fields:
        raise OperatorError("C8 nested type drift")
    return result

def _parse_c8_record(raw: bytes, schema_name: str) -> object:
    value = parse_canonical_no_duplicates(raw)
    fields, constructor, expected_record_type = C8_RECORD_SCHEMAS[schema_name]
    kinds = C8_FIELD_KINDS[schema_name]
    if type(value) is not dict:
        raise OperatorError("invalid C8 top-level type")
    if raw != canonical_json_bytes(value):
        raise OperatorError("noncanonical C8 bytes")
    if set(value) != set(fields) or len(value) != len(fields) or len(fields) != len(kinds):
        raise OperatorError("invalid C8 record schema")
    if value["record_type"] != expected_record_type or type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise OperatorError("invalid C8 record identity")
    claimed = _c8_convert("digest", value["self_digest"])
    unsigned = dict(value)
    unsigned["self_digest"] = ""
    if claimed != "sha256:" + hashlib.sha256(canonical_json_bytes(unsigned)).hexdigest():
        raise OperatorError("invalid C8 self digest")
    parsed = {name: _c8_convert(kind, value[name]) for name, kind in zip(fields, kinds, strict=True)}
    result = constructor(**parsed)
    if tuple(field.name for field in dataclasses.fields(result)) != fields:
        raise OperatorError("C8 record type drift")
    return result

def parse_c8_install_manifest(raw: bytes) -> C8InstallManifest:
    return _parse_c8_record(raw, "manifest")

def parse_c8_action_review(raw: bytes) -> C8ActionReview:
    return _parse_c8_record(raw, "review")

def parse_c8_action_envelope(raw: bytes) -> C8ActionEnvelope:
    return _parse_c8_record(raw, "envelope")

def parse_c8_success_result(raw: bytes) -> C8SuccessResult:
    return _parse_c8_record(raw, "success")

def parse_c8_stop_result(raw: bytes) -> C8StopResult:
    return _parse_c8_record(raw, "stop")
```

The privileged bootstrap is this exact review-bound UTF-8 source literal. It is self-contained stdlib code, uses `sys.orig_argv` to recover and authenticate the exact `-c` source actually executed by Python, reads stdin once, and never opens a manifest/review/envelope/installer path:

```python
C8_PRIVILEGED_BOOTSTRAP = r'''import hashlib
import json
import os
import re
import struct
import sys

MAGIC = b"C8FRM1\x00\x00"
HEADER = struct.Struct(">8sQQQQ")
LIMITS = (262144, 131072, 131072, 1048576)
MAX_FRAME_BYTES = HEADER.size + sum(LIMITS)
INSTALL_FILE_FIELDS = (
    "role", "source_path", "destination_path", "source_raw_sha256",
    "expected_before_raw_sha256", "owner_uid", "owner_gid", "mode",
)
MANIFEST_FIELDS = (
    "record_type", "schema_version", "action_id", "source_commit_oid",
    "source_tree_oid", "cli_path", "cli_git_blob_oid", "cli_raw_sha256",
    "helper_path", "helper_git_blob_oid", "helper_raw_sha256",
    "c7_handoff_raw_sha256", "task12_packet_path",
    "task12_packet_raw_sha256", "host_binding_path",
    "host_binding_raw_sha256", "install_files", "fixed_root",
    "authority_socket_path", "repository_uid", "repository_gid",
    "sudo_executable", "sudo_raw_sha256", "sudo_owner_uid",
    "sudo_owner_gid", "sudo_mode", "python_executable",
    "python_raw_sha256", "python_owner_uid", "python_owner_gid",
    "python_mode", "install_program_path", "install_program_raw_sha256",
    "privileged_bootstrap", "privileged_bootstrap_raw_sha256",
    "install_argv", "release_argv", "cwd", "allowed_effect_classes",
    "result_root", "journal_contract", "expected_before_state",
    "expires_at_utc", "replay_identity", "self_digest",
)
REVIEW_FIELDS = (
    "record_type", "schema_version", "review_id", "review_packet_path",
    "review_packet_raw_sha256", "reviewer_result_path",
    "reviewer_result_raw_sha256", "manifest_path", "manifest_raw_sha256",
    "execution_binding_digest", "required_dimension_verdicts",
    "critical_findings", "high_findings", "medium_findings", "decision",
    "one_use", "issued_at_utc", "not_after_utc",
    "reviewer_identity_digest", "self_digest",
)
ENVELOPE_FIELDS = (
    "record_type", "schema_version", "envelope_id", "manifest_path",
    "manifest_raw_sha256", "review_path", "review_raw_sha256",
    "reviewer_result_path", "reviewer_result_raw_sha256",
    "execution_binding_digest", "one_use_token_digest", "self_digest",
)
BINDING_FIELDS = MANIFEST_FIELDS[2:-1]
DIMENSIONS = (
    ("Host", "PASS"), ("Authority", "PASS"), ("Command", "PASS"),
    ("Recovery", "PASS"), ("Security", "PASS"),
)

def stop(message):
    raise SystemExit("C8 privileged authentication failed: " + message)

def no_duplicates(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            stop("duplicate JSON key")
        value[key] = item
    return value

def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

def raw_digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()

def require_digest(value):
    if type(value) is not str or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
        stop("invalid digest")

def require_path(value):
    if type(value) is not str or not value.startswith("/") or os.path.normpath(value) != value:
        stop("invalid absolute path")
    if "\x00" in value or "\n" in value or "\r" in value:
        stop("invalid path bytes")

def parse_record(raw, fields, record_type):
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        stop("invalid JSON: " + type(error).__name__)
    if type(value) is not dict or set(value) != set(fields) or len(value) != len(fields):
        stop("invalid record fields")
    if raw != canonical(value):
        stop("noncanonical record")
    if value["record_type"] != record_type:
        stop("invalid record type")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        stop("invalid schema version")
    require_digest(value["self_digest"])
    unsigned = dict(value)
    unsigned["self_digest"] = ""
    if value["self_digest"] != raw_digest(canonical(unsigned)):
        stop("invalid self digest")
    return value

def parse_frame(frame):
    if len(frame) < HEADER.size:
        stop("truncated frame header")
    magic, *lengths = HEADER.unpack_from(frame, 0)
    if magic != MAGIC or any(length == 0 for length in lengths):
        stop("invalid frame header")
    if any(length > limit for length, limit in zip(lengths, LIMITS, strict=True)):
        stop("frame member too large")
    if len(frame) != HEADER.size + sum(lengths):
        stop("truncated or extra frame bytes")
    members = []
    offset = HEADER.size
    for length in lengths:
        member = frame[offset:offset + length]
        members.append(member)
        offset += length
    if offset != len(frame) or len(members) != 4:
        stop("invalid frame cardinality")
    return tuple(members)

def freeze(value):
    if type(value) is dict:
        return tuple((key, freeze(value[key])) for key in sorted(value))
    if type(value) is list:
        return tuple(freeze(item) for item in value)
    if value is None or type(value) in (str, int, bool):
        return value
    stop("unfreezable manifest value")

frame = sys.stdin.buffer.read(MAX_FRAME_BYTES + 1)
if len(frame) > MAX_FRAME_BYTES:
    stop("frame exceeds maximum")
manifest_raw, review_raw, envelope_raw, installer_raw = parse_frame(frame)
manifest = parse_record(
    manifest_raw, MANIFEST_FIELDS, "stage_d_e4_c8_install_manifest_v1",
)
review = parse_record(
    review_raw, REVIEW_FIELDS, "stage_d_e4_c8_action_review_v1",
)
envelope = parse_record(
    envelope_raw, ENVELOPE_FIELDS, "stage_d_e4_c8_action_envelope_v1",
)

if type(sys.orig_argv) is not list or len(sys.orig_argv) != 4:
    stop("invalid Python original argv")
if sys.orig_argv[:3] != ["/usr/bin/python3", "-I", "-c"]:
    stop("invalid Python original argv prefix")
actual_bootstrap = sys.orig_argv[3]
if type(actual_bootstrap) is not str or not actual_bootstrap.endswith("\n"):
    stop("invalid running bootstrap")
if manifest["privileged_bootstrap"] != actual_bootstrap:
    stop("running bootstrap differs from manifest")
if manifest["privileged_bootstrap_raw_sha256"] != raw_digest(actual_bootstrap.encode("utf-8")):
    stop("running bootstrap digest differs")
expected_argv = [
    "/usr/bin/sudo", "--non-interactive", "/usr/bin/python3", "-I", "-c",
    actual_bootstrap,
]
if manifest["sudo_executable"] != "/usr/bin/sudo":
    stop("invalid sudo executable")
if manifest["python_executable"] != "/usr/bin/python3":
    stop("invalid Python executable")
if manifest["install_argv"] != expected_argv:
    stop("invalid reviewed install argv")

if type(manifest["install_files"]) is not list or len(manifest["install_files"]) != 4:
    stop("invalid install-file cardinality")
roles = ("task12_packet", "fixed_root_pin", "packet_digest_pin", "host_binding")
for index, item in enumerate(manifest["install_files"]):
    if type(item) is not dict or set(item) != set(INSTALL_FILE_FIELDS):
        stop("invalid install-file schema")
    if item["role"] != roles[index]:
        stop("invalid install-file order")
    require_path(item["source_path"])
    require_path(item["destination_path"])
    require_digest(item["source_raw_sha256"])
    if item["expected_before_raw_sha256"] is not None:
        require_digest(item["expected_before_raw_sha256"])
    for name in ("owner_uid", "owner_gid", "mode"):
        if type(item[name]) is not int or item[name] < 0:
            stop("invalid install-file integer")
for name in (
    "cli_path", "helper_path", "task12_packet_path", "host_binding_path",
    "fixed_root", "authority_socket_path", "install_program_path", "cwd",
    "result_root",
):
    require_path(manifest[name])
for name in (
    "cli_raw_sha256", "helper_raw_sha256", "c7_handoff_raw_sha256",
    "task12_packet_raw_sha256", "host_binding_raw_sha256", "sudo_raw_sha256",
    "python_raw_sha256", "install_program_raw_sha256",
    "privileged_bootstrap_raw_sha256",
):
    require_digest(manifest[name])
if manifest["install_program_raw_sha256"] != raw_digest(installer_raw):
    stop("installer bytes differ from manifest")

manifest_digest = raw_digest(manifest_raw)
review_digest = raw_digest(review_raw)
for name in (
    "review_packet_path", "reviewer_result_path", "manifest_path",
):
    require_path(review[name])
for name in ("manifest_path", "review_path", "reviewer_result_path"):
    require_path(envelope[name])
for name in (
    "review_packet_raw_sha256", "reviewer_result_raw_sha256",
    "manifest_raw_sha256", "execution_binding_digest",
    "reviewer_identity_digest",
):
    require_digest(review[name])
for name in (
    "manifest_raw_sha256", "review_raw_sha256",
    "reviewer_result_raw_sha256", "execution_binding_digest",
    "one_use_token_digest",
):
    require_digest(envelope[name])
if review["manifest_raw_sha256"] != manifest_digest:
    stop("review does not bind manifest")
if envelope["manifest_raw_sha256"] != manifest_digest:
    stop("envelope does not bind manifest")
if envelope["review_raw_sha256"] != review_digest:
    stop("envelope does not bind review")
if envelope["manifest_path"] != review["manifest_path"]:
    stop("manifest path mismatch")
if envelope["reviewer_result_path"] != review["reviewer_result_path"]:
    stop("reviewer-result path mismatch")
if envelope["reviewer_result_raw_sha256"] != review["reviewer_result_raw_sha256"]:
    stop("reviewer-result digest mismatch")
dimensions = tuple(
    (row.get("dimension"), row.get("verdict"))
    for row in review["required_dimension_verdicts"]
    if type(row) is dict and set(row) == {"dimension", "verdict"}
)
if dimensions != DIMENSIONS or len(review["required_dimension_verdicts"]) != 5:
    stop("review dimensions are not PASS")
if (
    type(review["critical_findings"]) is not int
    or type(review["high_findings"]) is not int
    or type(review["medium_findings"]) is not int
    or (review["critical_findings"], review["high_findings"], review["medium_findings"]) != (0, 0, 0)
):
    stop("review findings are not zero")
if review["decision"] != "pass" or review["one_use"] is not True:
    stop("review is not one-use PASS")
binding_value = {name: manifest[name] for name in BINDING_FIELDS}
binding_digest = raw_digest(canonical(binding_value))
if review["execution_binding_digest"] != binding_digest:
    stop("review execution binding mismatch")
if envelope["execution_binding_digest"] != binding_digest:
    stop("envelope execution binding mismatch")

manifest_items = tuple((name, freeze(manifest[name])) for name in MANIFEST_FIELDS)
code = compile(installer_raw, "<reviewed-c8-installer>", "exec", dont_inherit=True, optimize=0)
namespace = {
    "__name__": "__c8_reviewed_installer__",
    "__file__": "<reviewed-c8-installer>",
}
exec(code, namespace, namespace)
entry = namespace.get("install_from_verified_frame")
if not callable(entry):
    stop("fixed installer entry point missing")
result = entry(manifest_items=manifest_items, manifest_raw_bytes=manifest_raw)
if type(result) is not int or result != 0:
    stop("installer entry point failed")
'''
import struct

C8_PRIVILEGED_BOOTSTRAP_RAW_SHA256 = "sha256:236fd4c8d2d21bec125077ee85905e7d7912437b1c3cbce316fcd9d6d44bf28c"
C8_FRAME_MAGIC = b"C8FRM1\x00\x00"
C8_FRAME_HEADER = struct.Struct(">8sQQQQ")
C8_FRAME_LIMITS = (262144, 131072, 131072, 1048576)

def build_c8_privileged_frame(
    *, manifest_raw: bytes, review_raw: bytes,
    envelope_raw: bytes, installer_raw: bytes,
) -> bytes:
    members = (manifest_raw, review_raw, envelope_raw, installer_raw)
    if any(type(item) is not bytes for item in members):
        raise OperatorError("C8 frame member is not exact bytes")
    lengths = tuple(len(item) for item in members)
    if any(length == 0 or length > limit for length, limit in zip(lengths, C8_FRAME_LIMITS, strict=True)):
        raise OperatorError("C8 frame member size invalid")
    return C8_FRAME_HEADER.pack(C8_FRAME_MAGIC, *lengths) + b"".join(members)

def _c8_json_value(value: object) -> object:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _c8_json_value(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if type(value) is Path:
        return str(value)
    if type(value) is tuple:
        return [_c8_json_value(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise OperatorError("invalid C8 canonical value")

def c8_execution_binding_digest(manifest: C8InstallManifest) -> str:
    value = _c8_json_value(manifest)
    if type(value) is not dict or tuple(field.name for field in dataclasses.fields(manifest)) != C8_INSTALL_MANIFEST_FIELDS:
        raise OperatorError("invalid C8 manifest type")
    binding = {name: value[name] for name in C8_EXECUTION_BINDING_FIELDS}
    return raw_sha256(canonical_json_bytes(binding))
```

The parent and privileged copies use the same header, order and bounds: manifest, review, envelope, installer. The parser rejects a zero/oversize length, truncation, reordering, duplicate substitution, trailing byte or fifth member. Parent-side identity spies require the four arguments to be respectively `package.manifest_raw_bytes is manifest_raw`, `package.review_raw_bytes is review_raw`, `package.envelope_raw_bytes is envelope_raw`, and `package.install_program_raw_bytes is installer_raw`. Privileged-side spies wrap `hashlib.sha256` and `compile` and require the identical returned `installer_raw` object is hashed and compiled, while the identical returned `manifest_raw` object is hashed, parsed once and passed to `install_from_verified_frame`. The entry point accepts only the already deep-frozen `manifest_items` tuple and exact retained `manifest_raw_bytes`; it neither reparses nor reopens a package record.

The package parser then has this exact signature and algorithm:

```python
def load_c8_action_package(
    *, manifest_path: Path, review_path: Path, envelope_path: Path,
    result_root: Path,
) -> C8ActionPackage:
    manifest_raw = read_once_nofollow(manifest_path)
    manifest = parse_c8_install_manifest(manifest_raw)
    assert manifest.record_type == "stage_d_e4_c8_install_manifest_v1"
    assert manifest.schema_version == 1
    assert manifest.result_root == result_root
    assert manifest.allowed_effect_classes == C8_ALLOWED_EFFECT_CLASSES
    assert tuple(item.role for item in manifest.install_files) == (
        "task12_packet", "fixed_root_pin", "packet_digest_pin", "host_binding",
    )
    assert len({item.role for item in manifest.install_files}) == 4
    assert len({item.destination_path for item in manifest.install_files}) == 4
    review_raw = read_once_nofollow(review_path)
    review = parse_c8_action_review(review_raw)
    assert review.record_type == "stage_d_e4_c8_action_review_v1"
    assert review.manifest_path == manifest_path
    assert review.manifest_raw_sha256 == raw_sha256(manifest_raw)
    assert review.required_dimension_verdicts == (
        ("Host", "PASS"), ("Authority", "PASS"), ("Command", "PASS"),
        ("Recovery", "PASS"), ("Security", "PASS"),
    )
    assert (review.critical_findings, review.high_findings, review.medium_findings) == (0, 0, 0)
    assert review.decision == "pass" and review.one_use is True
    packet_path = review.review_packet_path
    assert raw_sha256(read_once_nofollow(packet_path / "review-packet.md")) == review.review_packet_raw_sha256
    reviewer_result_raw = read_once_nofollow(review.reviewer_result_path)
    assert review.reviewer_result_path == packet_path / "role-review-result.json"
    assert raw_sha256(reviewer_result_raw) == review.reviewer_result_raw_sha256
    validate_standard_packet(packet_path, risk_tier="high", require_result=True)
    validate_c8_reviewer_result(reviewer_result_raw, review.required_dimension_verdicts)
    envelope_raw = read_once_nofollow(envelope_path)
    envelope = parse_c8_action_envelope(envelope_raw)
    assert envelope.record_type == "stage_d_e4_c8_action_envelope_v1"
    assert envelope.manifest_path == manifest_path
    assert envelope.review_path == review_path
    assert envelope.manifest_raw_sha256 == raw_sha256(manifest_raw)
    assert envelope.review_raw_sha256 == raw_sha256(review_raw)
    assert envelope.reviewer_result_path == review.reviewer_result_path
    assert envelope.reviewer_result_raw_sha256 == review.reviewer_result_raw_sha256
    binding = c8_execution_binding_digest(manifest)
    assert review.execution_binding_digest == envelope.execution_binding_digest == binding
    assert manifest.sudo_executable == Path("/usr/bin/sudo")
    assert manifest.python_executable == Path("/usr/bin/python3")
    assert manifest.privileged_bootstrap == C8_PRIVILEGED_BOOTSTRAP
    assert manifest.privileged_bootstrap_raw_sha256 == C8_PRIVILEGED_BOOTSTRAP_RAW_SHA256
    assert raw_sha256(manifest.privileged_bootstrap.encode("utf-8")) == C8_PRIVILEGED_BOOTSTRAP_RAW_SHA256
    assert manifest.install_argv == (
        "/usr/bin/sudo", "--non-interactive", "/usr/bin/python3",
        "-I", "-c", C8_PRIVILEGED_BOOTSTRAP,
    )
    assert manifest.release_argv == (
        "/usr/bin/python3", "-m", "tools.ghb_phase1b.authority_deployment_cli",
        "e4-initial-release", "--fixed-root", str(manifest.fixed_root),
        "--output", str(result_root / "task12-initial-release-result.json"),
    )
    install_program_raw = read_once_nofollow(manifest.install_program_path)
    assert raw_sha256(install_program_raw) == manifest.install_program_raw_sha256
    validate_c8_program_identity(manifest, install_program_raw_bytes=install_program_raw)
    validate_c8_source_and_target_facts(manifest)
    validate_private_absent_result_root(result_root, manifest.journal_contract)
    return C8ActionPackage(
        manifest_path=manifest_path, manifest_raw_bytes=manifest_raw,
        manifest=manifest, review_path=review_path, review_raw_bytes=review_raw,
        review=review, reviewer_result_raw_bytes=reviewer_result_raw,
        envelope_path=envelope_path, envelope_raw_bytes=envelope_raw,
        envelope=envelope, install_program_path=manifest.install_program_path,
        install_program_raw_bytes=install_program_raw,
        install_program_raw_sha256=raw_sha256(install_program_raw),
        execution_binding_digest=binding,
    )
```

`read_once_nofollow` requires an absolute normalized path, rejects every symlink component, opens descriptor-relative with `O_NOFOLLOW|O_CLOEXEC`, requires a regular single-link file, reads once, and rereads only for explicit byte-stability comparison. Every `parse_c8_*` parser rejects duplicate keys, noncanonical bytes, an extra/missing/reordered field, wrong exact built-in type, invalid null, nonabsolute path, or invalid self digest. `validate_c8_program_identity` requires `/usr/bin/sudo` and `/usr/bin/python3` each equal its `realpath`, be a regular nonsymlink root-owned/root-group-owned file, match reviewed mode (`04755` for sudo and `0755` for Python), and match the C7-approved raw SHA-256. It receives the retained `install_program_raw_bytes`, hashes that object, validates the exact bootstrap literal/digest and both argv tuples, and never reopens the program. `C8ActionPackage` import-time field assertion equals `C8_ACTION_PACKAGE_FIELDS`. `validate_private_absent_result_root` rejects a pre-existing root, success, STOP, journal event, symlink, or alternate terminal filename.

The lifecycle helpers have exact signatures `build_c8_privileged_frame(*, manifest_raw: bytes, review_raw: bytes, envelope_raw: bytes, installer_raw: bytes) -> bytes` and `record_c8_privileged_child_stop(*, package: C8ActionPackage, write_error: BaseException | None, child_status: int) -> NoReturn`. The STOP helper decodes `WIFEXITED/WEXITSTATUS/WIFSIGNALED/WTERMSIG`, snapshots the four targets, writes one no-replace terminal under the existing journal contract, sets retry false, and returns no execution path.

The one-shot parser has an exact typed return and validates each mutation, not only the terminal summary:

```python
def validate_c8_action_result(
    *, raw: bytes, package: C8ActionPackage,
    observed_state: C8StateSnapshot,
) -> C8SuccessResult | C8StopResult:
    value = parse_canonical_no_duplicates(raw)
    if value.get("status") == "success":
        result = parse_c8_success_result(raw)
        assert result.record_type == "stage_d_e4_c8_success_result_v1"
        assert result.exit_code == 0 and result.mandatory_stop is True
        assert result.action_id == package.manifest.action_id
        assert bind_c8_outer_digests(result, package)
        labels = tuple(f"{item.effect_class}:{item.role}" for item in result.effects)
        assert labels == C8_SUCCESS_EFFECT_SEQUENCE
        assert tuple(item.role for item in result.installed_files) == (
            "task12_packet", "fixed_root_pin", "packet_digest_pin", "host_binding",
        )
        validate_c8_install_effects(result.effects[:4], package.manifest.install_files)
        validate_c8_initial_release_effect(result.effects[4], result.before_state, result.after_state)
        validate_c8_terminal_write(result.effects[5], result.journal_head_raw_sha256)
        assert result.after_state == observed_state
        return result
    result = parse_c8_stop_result(raw)
    assert result.record_type == "stage_d_e4_c8_stop_result_v1"
    assert result.status == "stop" and result.exit_code == 20
    assert result.retry_permitted is False and result.mandatory_stop is True
    assert result.action_id == package.manifest.action_id
    assert bind_c8_outer_digests(result, package)
    labels = tuple(f"{item.effect_class}:{item.role}" for item in result.completed_effects)
    assert labels[:-1] == C8_SUCCESS_EFFECT_SEQUENCE[:len(labels) - 1]
    assert not labels or labels[-1] == "result_journal_write:terminal"
    validate_c8_observed_prefix(result, package.manifest, observed_state)
    return result
```

The negative matrix mutates every top-level and nested field, each of four roles/destinations/digests/owners/groups/modes, both executable identities, bootstrap literal/digest, both argv tuples, before snapshot, dimension/result bytes, expiry/replay identity, allowed-effect order, journal names, success/STOP prefix, and after state. It separately replaces installer/manifest/review/envelope paths after the retained reads; mutates every frame header/member/order/length/extra-byte case; injects partial write/EINTR/EPIPE/child exit/signal; and spies on retained-object identity. Every pre-launch mutation fails before sudo and every pre-mutation-window child failure leaves host/Authority unchanged; later child failure uses the exact bounded STOP prefix.

- [ ] **Step 1a: Run the C8 prewrite negative checks**

Install/verify the common handoff helper; run `bind_reviewed_handoff C7 .superpowers/sdd/2026-08-14-stage-d-e4-operator-qualified-convergence-implementation/task-09-c7/R0/handoff.json` and `bind_reviewed_handoff C5` against Task 7's canonical handoff. Validate both ignored packet files and `SHA256SUMS` against the bound digests. Re-run read-only host probes and require equality with C7; require all four destinations absent or in the exact separately reviewed predecessor state. Require deployed checkout equals `C5_PUSHED_COMMIT/TREE`, source worktree clean, socket/service identities stable, and current lock head equals C7.

Resolve `/usr/bin/sudo` and `/usr/bin/python3` with `realpath`; require the results are the same literal paths, regular nonsymlink files owned by UID/GID `0/0`, modes `04755` and `0755`, and raw digests exactly `C7_SUDO_RAW_SHA256` and `C7_PYTHON_RAW_SHA256`. A missing setuid bit, PATH-only executable, wrapper, owner/mode/digest drift, or alternate executable stops before action-package construction.

Run the four focused Task12 initial-release/CLI FQNs and require `Ran 4 / OK`, no other header. Capture Authority and both ledger raw bytes/heads before action. Adapter/Popen/provider/model/Canary/Screen counts are zero.

- [ ] **Step 1b: Build the exact C8 host-action manifest**

Create the install program through `apply_patch`, descriptor-read/hash its exact bytes once, and build canonical `stage_d_e4_c8_install_manifest_v1` with `C8_INSTALL_MANIFEST_FIELDS`. Populate the four `C8_INSTALL_FILE_FIELDS` rows in their fixed role order; bind source commit/tree, CLI/helper Git blobs and raw bytes, C7 handoff/packet/host bytes, exact fixed root/socket/UID/GID, exact sudo/Python/program identities, literal `C8_PRIVILEGED_BOOTSTRAP` plus `C8_PRIVILEGED_BOOTSTRAP_RAW_SHA256`, exact six-element install argv, release argv, cwd, expected before snapshot, exact `C8_ALLOWED_EFFECT_CLASSES`, private absent result root and journal names, fresh action id/expiry/replay identity, and self digest. Run `parse_c8_install_manifest`, bootstrap `ast.parse`, exact bootstrap-digest recomputation, and the full nested/frame mutation matrix before writing the review packet.

- [ ] **Step 1c: Freeze and validate the C8 action packet**

Freeze `.agent-state/runs/20260814-stage-d-e4-task10-c8-action/role-review/deployment` and validate it at high risk.

- [ ] **Step 1d: Obtain the independent C8 action verdict**

Obtain independent Host/Authority/Command/Recovery/Security PASS `0/0/0`. The PASS is one-use and binds every byte and target; drift requires STOP before sudo/write.

- [ ] **Step 1e: Bind the actual reviewer result and build the C8 envelope**

Require the action packet with `--require-result`. Hash its actual `review-packet.md` and `role-review-result.json`; build canonical `stage_d_e4_c8_action_review_v1` with `C8_ACTION_REVIEW_FIELDS`, then canonical `stage_d_e4_c8_action_envelope_v1` with `C8_ACTION_ENVELOPE_FIELDS`. Their manifest/raw/binding fields transitively bind the bootstrap literal/digest, installer digest and exact argv. Run `load_c8_action_package` against the actual paths and require the resulting frozen manifest/review/envelope/install-program raw-byte snapshots reproduce the reviewed execution binding. No action-review or envelope field duplicates an executable value.

- [ ] **Step 2: Execute the reviewed installer once and revalidate all four files**

The reviewed argv is exactly `("/usr/bin/sudo","--non-interactive","/usr/bin/python3","-I","-c",C8_PRIVILEGED_BOOTSTRAP)`. Load the three package records and installer bytes once, build the exact four-member frame from those retained objects, then use one pipe/fork child and literal `execv` without shell interpolation or PATH lookup:

```bash
/usr/bin/python3 - "$C8_ACTION_MANIFEST" "$C8_ACTION_REVIEW" "$C8_ACTION_ENVELOPE" "$C8_RESULT_ROOT" <<'PY'
import os, sys
from pathlib import Path
from tools.ghb_phase1b.e4_operator import (
    build_c8_privileged_frame,
    load_c8_action_package,
    record_c8_privileged_child_stop,
)

manifest_path, review_path, envelope_path, result_root = map(Path, sys.argv[1:])
package = load_c8_action_package(
    manifest_path=manifest_path,
    review_path=review_path,
    envelope_path=envelope_path,
    result_root=result_root,
)
argv = package.manifest.install_argv
assert type(argv) is tuple and len(argv) == 6
assert argv == (
    "/usr/bin/sudo", "--non-interactive", "/usr/bin/python3",
    "-I", "-c", package.manifest.privileged_bootstrap,
)
manifest_raw = package.manifest_raw_bytes
review_raw = package.review_raw_bytes
envelope_raw = package.envelope_raw_bytes
installer_raw = package.install_program_raw_bytes
frame = build_c8_privileged_frame(
    manifest_raw=manifest_raw,
    review_raw=review_raw,
    envelope_raw=envelope_raw,
    installer_raw=installer_raw,
)

read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
pid = os.fork()
if pid == 0:
    try:
        os.close(write_fd)
        if read_fd != 0:
            os.dup2(read_fd, 0, inheritable=True)
            os.close(read_fd)
        else:
            os.set_inheritable(read_fd, True)
        os.execv("/usr/bin/sudo", list(argv))
    except BaseException:
        os._exit(126)

os.close(read_fd)
write_error = None
try:
    remaining = memoryview(frame)
    while remaining:
        try:
            written = os.write(write_fd, remaining)
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError("zero-length C8 frame write")
        remaining = remaining[written:]
except BaseException as error:
    write_error = error
finally:
    os.close(write_fd)

while True:
    try:
        waited_pid, child_status = os.waitpid(pid, 0)
        break
    except InterruptedError:
        continue
assert waited_pid == pid
if (
    write_error is not None
    or not os.WIFEXITED(child_status)
    or os.WEXITSTATUS(child_status) != 0
):
    record_c8_privileged_child_stop(
        package=package,
        write_error=write_error,
        child_status=child_status,
    )
    raise SystemExit(20)
PY
```

The parent retries only interrupted/partial pipe writes and interrupted `waitpid`; it never retries the child or calls sudo twice. It closes the write end before waiting, reports an `EPIPE`, child signal, exit 126 or any nonzero exit as durable STOP, and records the exact observed installed-prefix state. If a child failure occurs after an evidenced host mutation began, `record_c8_privileged_child_stop` uses the existing bounded prefix/recovery classifier; otherwise all four targets must remain unchanged. The child inherits package descriptors only as close-on-exec, duplicates only the frame read end to stdin, and cannot receive a path argument. The privileged bootstrap reads stdin once, self-authenticates the actual `-c` bytes via `sys.orig_argv`, authenticates the exact raw package and PASS review relationships, hashes and compiles the same retained installer object, and invokes `install_from_verified_frame` with the same retained manifest raw object. It contains no repository import and no `open` call.

The reviewed installer's fixed `install_from_verified_frame(*, manifest_items, manifest_raw_bytes) -> int` entry point consumes only that deep-frozen verified snapshot/raw object. It does not parse JSON or reopen installer/manifest/review/envelope. It opens only the four reviewed source/destination parents without following symlinks; checks expected predecessor state; creates same-directory 0600 temporary regular files with `O_CREAT|O_EXCL|O_NOFOLLOW`; full-writes and fsyncs; applies exact owner/group/mode; rereads; atomically renames each named destination; fsyncs each parent; and emits a canonical four-entry receipt. It has no path/glob/environment/config discovery and refuses any fifth entry.

Reopen all four destinations descriptor-relative and require exact bytes, raw digest, owner/group/mode, regular single-link type, canonical absolute path, and host-binding reconstruction. Require the Authority service independently loads the same packet digest. Static negative controls replace each mutable package/installer pathname after parent preflight and require no privileged reopen; mutate frame magic/length/order/member/extra byte, bootstrap source/digest/argv, installer digest, PASS fields and binding; force `EINTR`, partial write, `EPIPE`, nonzero exit and signal; and assert exactly one fork/exec/sudo attempt. All pre-mutation failures leave host state unchanged, and the identity spy proves the privileged hash and `compile` receive the exact same `installer_raw` object returned by the one frame parse.

- [ ] **Step 3: Invoke the fixed initial-release CLI exactly once**

```bash
set +e
/usr/bin/python3 -m tools.ghb_phase1b.authority_deployment_cli \
  e4-initial-release \
  --fixed-root "$C7_FIXED_ROOT" \
  --output "$C8_RESULT_ROOT/task12-initial-release-result.json" \
  >"$C8_RESULT_ROOT/initial-release.stdout" \
  2>"$C8_RESULT_ROOT/initial-release.stderr"
c8_release_exit=$?
set -e
printf '%s\n' "$c8_release_exit" >"$C8_RESULT_ROOT/initial-release.exit"
```

This command is invoked once. On any nonzero/ambiguous outcome, persist the reviewed STOP receipt, do not retry, and block C9.

On exit 0, parse the initial-release result through current production validators. Require exact result field set; `record_type="stage_d_e4_initial_release_result_v1"`; schema built-in integer 1; `publication_status="committed"`; exact Task12 packet digest; self digest; Authority UID/head; candidate/fixed-root binding; Canary selected/open with call count 0 and all permit/issue/intent/marker fields null; Screen dormant/unopened with count 0 and all corresponding fields null; caps Canary 1, Screen 40, Generation 41. No adapter/Popen/provider/model/Canary/Screen call occurs.

Publish exactly one no-replace `c8-success-v1.json` or `c8-stop-v1.json`, then run `validate_c8_action_result` against freshly reread Authority and both ledger bytes. SUCCESS must reproduce all six ordered effects and the exact after snapshot. STOP must reproduce the exact safe prefix plus terminal journal write, set `retry_permitted=false`, and block C9. A missing/extra/reordered mutation, file/head/owner/mode drift, result overwrite, or alternate terminal name is rejection.

- [ ] **Step 4a: Build and install the non-secret release evidence**

Build canonical `stage_d_e4_task12_authority_release_v1` with exact fields:

```python
C8_RELEASE_FIELDS = (
    "record_type", "schema_version", "action_id", "c7_handoff_raw_sha256",
    "action_manifest_raw_sha256", "action_review_raw_sha256",
    "action_envelope_raw_sha256", "reviewer_result_raw_sha256",
    "installed_files", "installed_file_set_digest", "release_result_raw_sha256",
    "terminal_raw_sha256", "journal_head_raw_sha256", "before_state",
    "after_state", "effects",
    "authority_head_before", "authority_head_after",
    "active_state_self_digest", "canary_ledger_head",
    "canary_ledger_self_digest", "canary_counted_calls",
    "screen_ledger_head", "screen_ledger_self_digest",
    "screen_counted_calls", "generation_call_count", "effect_counters",
    "mandatory_stop", "self_digest",
)
```

Require counts `0/0/0`, `mandatory_stop=True`, exact four installed entries, and all unallowed effects zero. Install evidence and root3 only through `apply_patch`; run canonical/schema/head replay, strict root validators, full root-state self-check, byte caps, exact-four/protected-zero, `git diff --check`, and clean index.

- [ ] **Step 4b: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task12-authority-release.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record e4 operator release"
```

Require sole parent `C7_REVIEWED_COMMIT`, exact subject/scope, installed source/operator bytes equal C7, and no tracked/index dirt.

- [ ] **Step 4c: Freeze and validate the C8 result packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task10-c8-r0/role-review/security` at high risk.

- [ ] **Step 4d: Obtain the independent C8 result verdict**

Obtain independent Host/Authority/Recovery/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the C8 handoff**

Derive and validate Task 10 `handoff.json`. The exact next-authority sentence is: **reviewed C8 is eligible only to request a fresh Task 11 C9 `c9-canary` one-use package; it grants no Canary invocation, Screen action, or close authority.**

---

### Task 11: C9 — Run Exactly One Reviewed Canary Action

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task13-canary-result.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: canonical action manifest/review/envelope, eleven input files, private result journal, raw logs, snapshots, STOP, and role-review packet
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network/push, host install, source repair, Screen open/invoke/close, second Canary invocation, implicit retry, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 10 values; installed C7 CLI/helper blobs; exact C8 Authority/Canary/Screen before state; and C9 input roles listed in the CO contract.
- Derives before invocation from validated actual bytes: `C9_ACTION_ID`, `C9_ENVELOPE_PATH`, `C9_RESULT_ROOT`, and `C9_RAW_DIR`.
- Produces `C9_REVIEWED_COMMIT`, `C9_REVIEWED_TREE`, `C9_RESULT_BLOB_OID`, `C9_RESULT_RAW_SHA256`, `C9_ACTION_ID`, `C9_TERMINAL_RAW_SHA256`, `C9_JOURNAL_HEAD_RAW_SHA256`, `C9_AUTHORITY_HEAD`, `C9_CANARY_LEDGER_HEAD`, `C9_SCREEN_LEDGER_HEAD`, `C9_CANARY_RECEIPT_RAW_SHA256`, and `ROOT3_DIGEST`.

- [ ] **Step 1a: Run the closed C9 negative preflight**

Run `bind_reviewed_handoff C8` against Task 10's canonical handoff, then validate C8 evidence. Reopen installed CLI/helper, Task12 packet, host binding, pins, active state, and both ledgers without following symlinks; require exact C7/C8 bytes and heads. Require Canary selected/open, zero reserved attempts/calls, Screen dormant/unopened, Generation count 0, no existing C9 action/result root, and stable socket/peer facts.

- [ ] **Step 1b: Build the actual-byte-bound C9 manifest**

Write the eleven canonical input files in the exact C9 role order from the CO contract. Every file contains one authoritative value only. Build the action manifest with operation `c9-canary`, a fresh one-use action id, installed source commit/tree and CLI/helper bytes, literal argv/cwd, target/fixed-root/socket/UID/GID, exact input path/raw-digest array, before roles, new private result root, allowed effects exactly `["authority_transition","canary_ledger_transition","canary_invocation","result_journal_write"]`, canonical expiry, null recovery, and self digest.

- [ ] **Step 1c: Obtain the independent C9 action review**

Independently reconstruct and review the manifest. The action review must PASS Spec/Authority/Command/Recovery/Security `0/0/0`, one-use true, and bind the manifest raw digest plus execution-binding digest.

- [ ] **Step 1d: Build and validate the C9 envelope**

Build the envelope only after review and bind its actual raw bytes. Run `load_operator_execution_package` read-only and require operation/action/source/blob/argv/input equality. Any negative mutation must fail with zero journal, Authority, ledger, adapter, or invocation effects.

- [ ] **Step 2: Execute the exact CLI once**

```bash
set +e
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  stage-d-e4-operator c9-canary \
  --envelope "$C9_ENVELOPE_PATH" \
  --result-root "$C9_RESULT_ROOT" \
  >"$C9_RAW_DIR/operator.stdout" \
  2>"$C9_RAW_DIR/operator.stderr"
c9_exit=$?
set -e
printf '%s\n' "$c9_exit" >"$C9_RAW_DIR/operator.exit"
```

The variables are resolved paths from the validated envelope, not caller-selected action values. Invoke this command once. Exit 20/64, missing terminal, or ambiguous state is STOP and blocks C10; never retry or reuse the action id.

- [ ] **Step 3: Parse SUCCESS and prove the exact transition sequence**

Require exit 0 and call:

```python
terminal = validate_operator_terminal_result(
    raw=terminal_path.read_bytes(),
    expected_operation="c9-canary",
    expected_action_id=C9_ACTION_ID,
)
```

Require one SUCCESS terminal and no STOP file; journal chain/digests/fsync proof valid; completed transitions exactly `permit_issue`, `attempt_reserve`, `canary_invocation`, `canary_commit`, `canary_close`, `screen_handoff`; invocation started true; counted Canary calls 1; counted Screen calls 0; Generation count 1; one V3 guard/egress receipt; no replacement/retry.

Re-read Authority and ledgers. Canary is terminalized/closed with exact one counted attempt. Handoff selected Screen but did not open it or issue its permit. Screen call count remains 0. Source/CLI/helper/route/permit/receipt/heads all equal terminal/package values.

- [ ] **Step 4a: Build and install the closed C9 result**

Create canonical `stage_d_e4_task13_canary_result_v1` with exact fields:

```python
C9_RESULT_FIELDS = (
    "record_type", "schema_version", "action_id", "c8_release_raw_sha256",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "execution_binding_digest", "terminal_raw_sha256",
    "journal_head_raw_sha256", "authority_head_before",
    "authority_head_after", "canary_ledger_head_before",
    "canary_ledger_head_after", "screen_ledger_head_before",
    "screen_ledger_head_after", "canary_receipt_raw_sha256",
    "completed_transitions", "counted_canary_calls",
    "counted_screen_calls", "generation_call_count", "handoff_completed",
    "effect_counters", "mandatory_stop", "self_digest",
)
```

Require `1/0/1`, handoff true, mandatory stop true, and all effects outside the reviewed set zero. Apply evidence/root3, validate canonical bytes and state replay, run strict root validators, full self-check, byte caps, exact-four/protected-zero, and `git diff --check`.

- [ ] **Step 4b: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task13-canary-result.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record e4 operator canary"
```

Require sole parent `C8_REVIEWED_COMMIT`, exact subject/scope, and clean tracked/index state.

- [ ] **Step 4c: Freeze and validate the C9 result packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task11-c9-r0/role-review/security` at high risk.

- [ ] **Step 4d: Obtain the independent C9 result verdict**

Obtain independent Authority/Canary/Recovery/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the C9 handoff**

Derive and validate Task 11 `handoff.json`. The exact next-authority sentence is: **reviewed C9 is eligible only to request a fresh Task 12 C10 read-only admission package; Screen open/invoke and close remain blocked.**

---

### Task 12: C10 — Run Read-Only Screen Admission with Exact UTC

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task14-screen-admission.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: action manifest/review/envelope, seven input files, before/after snapshots, private result journal, raw logs, STOP, and role-review packet
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network/push, host install, Authority/ledger mutation, permit issue, phase open, reserve, adapter/model/Canary/Screen invocation, close, retry, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 11 values and the exact C10 input roles from the CO contract, including canonical `C10_VERIFICATION_TIME_UTC`.
- Derives before invocation from validated actual bytes: `C10_ACTION_ID`, `C10_ENVELOPE_PATH`, `C10_RESULT_ROOT`, and `C10_RAW_DIR`.
- Produces `C10_REVIEWED_COMMIT`, `C10_REVIEWED_TREE`, `C10_ADMISSION_BLOB_OID`, `C10_ADMISSION_RAW_SHA256`, `C10_ACTION_ID`, `C10_TERMINAL_RAW_SHA256`, `C10_JOURNAL_HEAD_RAW_SHA256`, `C10_VERIFICATION_TIME_UTC`, `C10_AUTHORITY_STATE_RAW_SHA256`, `C10_CANARY_LEDGER_RAW_SHA256`, `C10_SCREEN_LEDGER_RAW_SHA256`, and `ROOT3_DIGEST`.

- [ ] **Step 1a: Snapshot and validate the byte-equal C10 state**

Run `bind_reviewed_handoff C9` against Task 11's canonical handoff, then validate C9 evidence. Descriptor-read installed source, Authority, Canary ledger, and Screen ledger; save exact raw before bytes and heads. Require Canary closed with one call, Screen selected but unopened with zero calls, Generation count 1, no Screen permit/action/result root.

- [ ] **Step 1b: Parse and freeze the exact C10 UTC value**

The operator supplies one canonical timestamp matching `[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z`. Parse it through `parse_operator_utc`; require exact built-in `datetime`, `tzinfo is timezone.utc`, and round-trip equality. Reject offsets, fractional seconds, naive values, subclasses, leap-smearing strings, and noncanonical equivalents.

- [ ] **Step 1c: Build the actual-byte-bound C10 manifest**

Build the seven input files in the exact C10 role order. The `verification_time` file is the sole source of that timestamp; neither manifest nor review duplicates it. Build the manifest with operation `c10-screen-admission`, effects exactly `["read_only_verification","result_journal_write"]`, before roles for all three state files, and a fresh action/result identity.

- [ ] **Step 1d: Obtain the independent C10 action review**

Independent Spec/Authority/Risk/Command/Security review must PASS `0/0/0`.

- [ ] **Step 1e: Build and validate the C10 envelope**

Build the envelope only from the reviewed actual manifest bytes.

Negative package and timestamp matrices must fail before journal or state effects. A fake verifying spy requires `type(now_utc) is datetime` and `now_utc.tzinfo is timezone.utc`; passing the string is an explicit failure.

- [ ] **Step 2: Execute the read-only CLI exactly once**

```bash
set +e
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  stage-d-e4-operator c10-screen-admission \
  --envelope "$C10_ENVELOPE_PATH" \
  --result-root "$C10_RESULT_ROOT" \
  >"$C10_RAW_DIR/operator.stdout" \
  2>"$C10_RAW_DIR/operator.stderr"
c10_exit=$?
set -e
printf '%s\n' "$c10_exit" >"$C10_RAW_DIR/operator.exit"
```

Invoke once. Any nonzero exit, STOP terminal, or state drift blocks C11-preclose and cannot be retried with the same action.

- [ ] **Step 3: Parse the result and prove byte-for-byte nonmutation**

Require exit 0 and validate the terminal for operation `c10-screen-admission` and exact action id. Require SUCCESS only; completed transitions exactly `risk_acceptance_verified`; invocation started false; Canary/Screen/Generation effect counts `0/0/0` for this action; no permit/open/reserve/adapter/close effect.

Immediately reread Authority, Canary ledger, and Screen ledger with the same safe protocol. Require each entire raw byte string and raw SHA-256 equals its before snapshot, not merely selected fields. Risk acceptance/result identities must bind C9, source/runtime/route, exact UTC, host, and operator package.

- [ ] **Step 4a: Build and install the C10 admission evidence**

Create canonical `stage_d_e4_task14_screen_admission_v1` with exact fields:

```python
C10_ADMISSION_FIELDS = (
    "record_type", "schema_version", "action_id", "c9_result_raw_sha256",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "execution_binding_digest", "verification_time_utc",
    "verification_datetime_type", "verification_timezone_identity",
    "terminal_raw_sha256", "journal_head_raw_sha256",
    "authority_state_raw_sha256", "canary_ledger_raw_sha256",
    "screen_ledger_raw_sha256", "state_byte_equal",
    "risk_acceptance_digest", "effect_counters", "mandatory_stop",
    "self_digest",
)
```

Require datetime type marker `builtins.datetime`, timezone marker `datetime.timezone.utc`, `state_byte_equal=True`, mandatory stop true, and every non-result effect zero. Apply evidence/root3, run canonical/schema/state checks, strict root validators, full self-check, byte caps, exact-four/protected-zero, `git diff --check`, and clean index.

- [ ] **Step 4b: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task14-screen-admission.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record e4 operator screen admission"
```

Require sole parent `C9_REVIEWED_COMMIT`, exact subject/scope.

- [ ] **Step 4c: Freeze and validate the C10 result packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task12-c10-r0/role-review/security` at high risk.

- [ ] **Step 4d: Obtain the independent C10 result verdict**

Obtain independent Authority/Risk/Read-Only/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the C10 handoff**

Derive and validate Task 12 `handoff.json`. The exact next-authority sentence is: **reviewed C10 is eligible only to request a fresh Task 13 C11-preclose execution package; it grants no Screen open/invocation or close authority.**

---

### Task 13: C11-Preclose — Execute and Freeze Forty Selected Screen Slots

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task15-screen-preclose.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: action manifest/review/envelope, eleven input files, private result journal, attempt evidence roots, raw snapshots/logs, STOP, and role-review packet
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network/push, host install/source repair, Canary invocation, Screen close, third attempt for a slot, second replacement, implicit retry after process failure, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 12 values; reviewed CO `SELECTED_SLOT_FIELDS` identity `CO_SELECTED_SLOT_FIELDS_SHA256`; exact C10 state bytes; the eleven preclose input roles; C3 schedule/decision/source; C7 operator blobs; and exact `run_e4_screen_attempt_candidate_v1`.
- Derives before invocation from validated actual bytes: `C11_PRECLOSE_ACTION_ID`, `C11_PRECLOSE_ENVELOPE_PATH`, `C11_PRECLOSE_RESULT_ROOT`, and `C11_PRECLOSE_RAW_DIR`.
- Produces `C11_PRECLOSE_REVIEWED_COMMIT`, `C11_PRECLOSE_REVIEWED_TREE`, `C11_PRECLOSE_AGGREGATE_BLOB_OID`, `C11_PRECLOSE_AGGREGATE_RAW_SHA256`, `C11_PRECLOSE_ACTION_ID`, `C11_PRECLOSE_TERMINAL_RAW_SHA256`, `C11_PRECLOSE_JOURNAL_HEAD_RAW_SHA256`, `C11_OPEN_H2_AUTHORITY_HEAD`, `C11_OPEN_H2_SCREEN_LEDGER_HEAD`, `C11_SELECTED_SLOT_COUNT`, `C11_ATTEMPT_RECORD_COUNT`, `C11_SCREEN_CALL_COUNT`, `C11_GENERATION_CALL_COUNT`, and `ROOT3_DIGEST`.

- [ ] **Step 1a: Validate the reviewed admission and open-state preconditions**

Run `bind_reviewed_handoff C10`, `bind_reviewed_handoff CO`, `bind_reviewed_handoff C3`, and `bind_reviewed_handoff C7` against their canonical handoffs, then validate byte-equal admission evidence. Reopen exact Authority/ledgers and require equality with C10: Canary closed at one counted call; Screen selected/unopened with zero counted calls; Generation count 1; no Screen permit, attempt, evidence, or result root.

- [ ] **Step 1b: Build the one-use preclose manifest**

Validate the frozen schedule has exactly 40 unique ordered slots and the decision contract has the single pre-Popen replacement rule. Create the eleven input files in exact CO role order. Build an action manifest for `c11-screen-preclose` with source/operator/schedule/decision/heads, literal argv/cwd, fixed target, new private result root and evidence roots, allowed effects exactly `["authority_transition","screen_ledger_transition","screen_invocation","result_journal_write"]`, fresh action id/expiry, and null recovery.

- [ ] **Step 1c: Obtain the independent preclose action review**

Independent Spec/Authority/Schedule/Command/Recovery/Security review must PASS `0/0/0` and bind actual manifest bytes.

- [ ] **Step 1d: Build and validate the preclose envelope**

Build and validate the envelope afterward. Negative mutations fail before phase open, reserve, adapter, or result effects.

- [ ] **Step 2: Execute the preclose operator once**

```bash
set +e
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  stage-d-e4-operator c11-screen-preclose \
  --envelope "$C11_PRECLOSE_ENVELOPE_PATH" \
  --result-root "$C11_PRECLOSE_RESULT_ROOT" \
  >"$C11_PRECLOSE_RAW_DIR/operator.stdout" \
  2>"$C11_PRECLOSE_RAW_DIR/operator.stderr"
c11_preclose_exit=$?
set -e
printf '%s\n' "$c11_preclose_exit" >"$C11_PRECLOSE_RAW_DIR/operator.exit"
```

Invoke once. The operator opens Screen, issues/seals the exact H1 permit, and walks schedule order. For each slot it reserves one original attempt and calls the non-injectable candidate. Only a proven pre-Popen original with `invocation_started=False`, `model_call_count=0`, no egress receipt, and the frozen retryable code may reserve one replacement linked by `replacement_of`. A started attempt is consumed and selected; no replacement follows it. There is no third attempt, second replacement, internal process retry, or close call.

Any nonzero exit or STOP blocks further execution. Recovery requires a new separately reviewed observation action and cannot continue the schedule implicitly.

- [ ] **Step 3: Validate the exact-40 selected-slot aggregate while Screen remains open**

On exit 0, validate the terminal for `c11-screen-preclose`. Require SUCCESS only and a canonical aggregate with:

```python
C11_PRECLOSE_FIELDS = (
    "record_type", "schema_version", "action_id", "c10_admission_raw_sha256",
    "manifest_raw_sha256", "review_raw_sha256", "envelope_raw_sha256",
    "execution_binding_digest", "terminal_raw_sha256",
    "journal_head_raw_sha256", "source_commit_oid", "source_tree_oid",
    "cli_git_blob_oid", "cli_raw_sha256", "helper_git_blob_oid",
    "helper_raw_sha256", "schedule_digest", "decision_contract_digest",
    "authority_head_before", "authority_head_open_h2",
    "screen_ledger_head_before", "screen_ledger_head_open_h2",
    "selected_slot_count", "attempt_record_count", "selected_slots",
    "counted_screen_calls", "generation_call_count", "phase_status",
    "checkpoint", "absence_proofs", "close_call_count",
    "effect_counters", "mandatory_stop", "self_digest",
)
ABSENCE_PROOF_FIELDS = (
    "generation_42_absent", "screen_call_41_absent",
    "third_attempt_absent", "second_replacement_absent",
)
```

`record_type="stage_d_e4_task15_screen_preclose_v1"`, schema 1. `C11_PRECLOSE_FIELDS` must equal the CO module's literal `PRECLOSE_AGGREGATE_INPUT_FIELDS` before serialization. The parser imports the reviewed CO module's literal `SELECTED_SLOT_FIELDS`, recomputes `sha256(canonical_json_bytes(list(SELECTED_SLOT_FIELDS)))`, and requires exact equality with authenticated `CO_SELECTED_SLOT_FIELDS_SHA256` before parsing a row. `selected_slots` uses that one tuple identity and has exactly 40 rows in schedule order, unique slot ids, one selected report/receipt per row, and valid original/optional replacement chain: null replacement requires original selected; non-null replacement requires the eligibility digest, distinct linked ordinal, original `invocation_started=false`, and replacement selected. `selected_slot_count==40`; `attempt_record_count` equals the cardinality of the independently reconstructed original-plus-replacement records and may exceed 40; `counted_screen_calls==40`; `generation_call_count==41`; phase is `open`; checkpoint is `H2`; the exact `ABSENCE_PROOF_FIELDS` object contains four true booleans; `close_call_count==0`; and the exact ordered `PRECLOSE_EFFECT_COUNTER_CLASSES` rows reproduce journal effects.

Independently replay all Authority/ledger/journal/evidence raw bytes without trusting the aggregate: every counted invocation maps once to a selected slot; every noncounted original has exactly one valid replacement; no extra attempt/evidence path exists; source/route/permit/schedule/decision/operator identities match; Screen is still open H2.

- [ ] **Step 4a: Install the frozen aggregate and run exact-four gates**

Apply the canonical aggregate as the tracked evidence file and update root3 through `apply_patch`. Run aggregate replay, strict root validators, full self-check, byte caps, exact-four/protected-zero, `git diff --check`, exact-40 parser, open-H2 state parser, and clean index.

- [ ] **Step 4b: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task15-screen-preclose.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record e4 operator screen preclose"
```

Require sole parent `C10_REVIEWED_COMMIT`, exact subject/scope, and Screen remains open H2 after commit.

- [ ] **Step 4c: Freeze and validate the preclose result packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task13-c11-preclose-r0/role-review/execution-evidence` at high risk.

- [ ] **Step 4d: Obtain the independent preclose result verdict**

Obtain independent Authority/Screen/Aggregate/Recovery/Security PASS `0/0/0`.

- [ ] **Step 4e: Derive and validate the preclose handoff**

Derive and validate Task 13 `handoff.json`. The exact next-authority sentence is: **reviewed C11-preclose authorizes only assignment of the Task 14 independent close reviewer to review the frozen aggregate; close still requires that ordered review plus a separate close-only action authorization.**

---

### Task 14: C11-Close — Independently Review, Close Once, and Final STOP

**Files:**

- Create evidence: `docs/evidence/stage-d-e4-task15-screen-shadow-result.json`
- Modify status: `task_plan.md`
- Modify status: `findings.md`
- Modify status: `progress.md`
- Create ignored only: aggregate review, close manifest/action review/envelope, the three non-aggregate input files, private result journal, before/after snapshots, raw logs, STOP, and final role-review packet; the first input is the existing tracked aggregate itself
- Exact tracked scope: one `A 100644` evidence file plus three `M 100644` root-state files
- Forbidden: production/tests/specs/other evidence/artifacts/generators, starter-pack, benchmark, network/push, host install/source repair, permit issue, phase open, reserve, generate, adapter/model/Canary/Screen invocation, repair/recovery execution, second close, retry, sudo, deletion

**Interfaces:**

- Consumes reviewed Task 13 handoff, exact tracked aggregate bytes, current open-H2 Authority/Screen-ledger bytes, and an assigned independent close reviewer.
- Derives before invocation from the ordered reviewed bytes: `C11_CLOSE_ACTION_ID`, `C11_CLOSE_ENVELOPE_PATH`, `C11_CLOSE_RESULT_ROOT`, and `C11_CLOSE_RAW_DIR`.
- Produces `C11_CLOSE_REVIEWED_COMMIT`, `C11_CLOSE_REVIEWED_TREE`, `C11_CLOSE_RESULT_BLOB_OID`, `C11_CLOSE_RESULT_RAW_SHA256`, `C11_AGGREGATE_REVIEW_RAW_SHA256`, `C11_CLOSE_ACTION_ID`, `C11_CLOSE_TERMINAL_RAW_SHA256`, `C11_FINAL_AUTHORITY_HEAD`, `C11_FINAL_SCREEN_LEDGER_HEAD`, `C11_CLOSE_CALL_COUNT`, and `ROOT3_DIGEST`; it produces no next-action authority.

- [ ] **Step 1: Have one independent close reviewer review the frozen aggregate first**

Run `bind_reviewed_handoff C11-preclose` against Task 13's canonical handoff; this authenticates its actual result packet/action review/allowed-effect evidence before any close review. Validate the exact aggregate raw digest, committed open-H2 heads, and current byte equality while making no mutation. Assign one independent reviewer identity; the Task 13 implementer cannot fill this role.

The reviewer independently reconstructs all 40 schedule rows, attempt/replacement chains, report/receipt bytes, 40 counted Screen calls, Generation 41, source/operator/schedule/decision/route/permit identities, four absence proofs, zero close calls, and current open-H2 heads. Emit canonical:

```python
C11_AGGREGATE_REVIEW_FIELDS = (
    "record_type", "schema_version", "review_id", "aggregate_path",
    "aggregate_raw_sha256", "aggregate_self_digest",
    "source_commit_oid", "source_tree_oid", "cli_raw_sha256",
    "helper_raw_sha256", "authority_head_open_h2",
    "screen_ledger_head_open_h2", "selected_slot_count",
    "attempt_record_count", "counted_screen_calls",
    "generation_call_count", "spec_verdict", "quality_verdict",
    "security_verdict", "critical_findings", "high_findings",
    "medium_findings", "decision", "reviewer_identity_digest",
    "issued_at_utc", "self_digest",
)
```

Require `record_type="stage_d_e4_screen_preclose_aggregate_review_v1"`, schema 1, all verdicts PASS, counts `0/0/0`, decision `authorize-close-review-only`, selected slots 40, calls 40, Generation 41. This record authorizes only construction/review of the close action; it cannot execute close.

- [ ] **Step 2a: Build the separate close-only manifest**

Snapshot Authority and Screen ledger again. Require bytes/heads still equal the aggregate and aggregate review. Bind the four input references in exact close role order: the first path/raw digest is the exact committed Task 13 aggregate with no copied wrapper; the other three are the aggregate-review record, Authority-before record and Screen-ledger-before record. Each referenced raw object is retained by the one-read package loader.

Independently derive the exact deterministic Authority closed successor bytes/head and Screen-ledger closed successor bytes/head without writing them. Build a manifest for `c11-screen-close` with the fixed installed source/CLI/helper, literal close argv/cwd, fixed target, those four input raw digests, `allowed_effect_classes` exactly `("authority_close_transition","screen_ledger_open_h2_to_closed_transition","result_journal_write")`, and three `AUTHORIZED_EFFECT_BINDING_FIELDS` rows in that same order. Bind both external before/after raw SHA-256 pairs, both previous/new heads, exact `open/H2→closed/closed` phase/checkpoint and aggregate/review raw digests. Row three binds only the terminal target, absent-before state, exact journal contract and reviewed SUCCESS-or-STOP decision; its before/after raw digests, heads and phases/checkpoints are null. Bind fresh result root/action id/expiry, null recovery, and no execution object or role. Reject every terminal/package/journal future digest key in the manifest and package-core preimage.

- [ ] **Step 2b: Obtain the ordered close-action review**

The same assigned reviewer now emits the separate `stage_d_e4_operator_action_review_v1`. Require its `issued_at_utc` strictly later than the aggregate review, same reviewer identity digest, one-use true, PASS `0/0/0`, exact manifest/execution-binding digests, and decision PASS.

- [ ] **Step 2c: Build and validate the close envelope**

Only after both reviews build the envelope. The ordered raw pair and the three exact effect-binding rows are immutable. Recompute both expected successors and reject a missing/extra/reordered class, aggregate/review digest drift, or before/after byte/head/phase drift before envelope creation.

Static dependency inspection requires `_CloseDependencies` has only state reads, aggregate/review validators, and `close_execution_phase`. Reject members or closures named adapter, permit, issue, open, reserve, attempt, screen, canary, generation, recover, repair, callback, import, or execute.

- [ ] **Step 3: Execute the close-only CLI once**

```bash
set +e
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  stage-d-e4-operator c11-screen-close \
  --envelope "$C11_CLOSE_ENVELOPE_PATH" \
  --result-root "$C11_CLOSE_RESULT_ROOT" \
  >"$C11_CLOSE_RAW_DIR/operator.stdout" \
  2>"$C11_CLOSE_RAW_DIR/operator.stderr"
c11_close_exit=$?
set -e
printf '%s\n' "$c11_close_exit" >"$C11_CLOSE_RAW_DIR/operator.exit"
```

Invoke once. Exact open-H2 byte equality permits one `close_execution_phase`; any drift produces durable STOP with close count 0. An observed exact closed successor is recorded without a second call. Ambiguity is STOP. There is no retry, recovery execution, or reauthorization in this plan.

- [ ] **Step 4: Validate conditional close and prove zero execution capability**

For exit 0, validate SUCCESS for exact operation/action. Require completed transitions exactly `screen_close`; close call count 1; effect rows exactly `authority_close_transition`, `screen_ledger_open_h2_to_closed_transition`, `result_journal_write` in order. The first two rows are byte/head/phase-equal to their reviewed bindings; the third is target/contract/decision-equal and retains null before/after/head fields inside the terminal body. Authority and Screen ledger advance from the bound raw bytes/previous heads/open-H2 state to the exact bound raw bytes/new heads/closed state; selected slots/calls/Generation remain `40/40/41`; invocation started false for this action; all permit/open/reserve/adapter/model/generation/Canary/Screen-invocation counts zero; no evidence row changes. After no-replace publication, hash the reread terminal body into the nonserialized wrapper/handoff `terminal_raw_sha256` and require exact recomputation.

For exit 20, validate STOP, close call count 0, before bytes unchanged or exact already-closed observation as classified, and freeze the terminal blocker. STOP's result-journal row is still the third reviewed target/contract/decision effect with null future/self digest; its wrapper digest is computed only from the published STOP body. No Authority/Screen-ledger effect may be claimed unless its exact bound successor bytes are observed. Either outcome ends the plan; only SUCCESS satisfies the intended closed-state result.

Independently compare before/after raw objects and the operator journal. Reject a second close transition, any execution-related event, result overwrite, missing fsync proof, review-order drift, or aggregate mismatch.

- [ ] **Step 5a: Build and install the final close evidence**

Create canonical `stage_d_e4_task15_screen_shadow_result_v1`:

```python
C11_CLOSE_RESULT_FIELDS = (
    "record_type", "schema_version", "action_id",
    "preclose_aggregate_raw_sha256", "aggregate_review_raw_sha256",
    "manifest_raw_sha256", "action_review_raw_sha256",
    "envelope_raw_sha256", "execution_binding_digest",
    "terminal_status", "terminal_raw_sha256", "journal_head_raw_sha256",
    "allowed_effect_classes", "effect_bindings", "effects",
    "authority_raw_sha256_before", "authority_raw_sha256_after",
    "authority_head_before", "authority_head_after",
    "screen_ledger_raw_sha256_before", "screen_ledger_raw_sha256_after",
    "screen_ledger_head_before", "screen_ledger_head_after",
    "screen_phase_before", "screen_checkpoint_before",
    "screen_phase_after", "screen_checkpoint_after",
    "selected_slot_count", "attempt_record_count",
    "counted_screen_calls", "generation_call_count", "close_call_count",
    "formal_authorized", "m1_authorized", "m2_authorized",
    "dep_authorized", "probation_authorized", "production_authorized",
    "effect_counters", "mandatory_stop", "self_digest",
)
```

All six downstream authorization booleans are false and `mandatory_stop=True` for SUCCESS or STOP. Apply evidence/root3 through `apply_patch`; run canonical/state/journal/review-order/no-execution parsers, strict root validators, full self-check, byte caps, exact-four/protected-zero, `git diff --check`, and clean index.

- [ ] **Step 5b: Commit exact four**

```bash
git add -- \
  docs/evidence/stage-d-e4-task15-screen-shadow-result.json \
  findings.md progress.md task_plan.md
git commit -m "docs(stage-d): record e4 operator screen close"
```

Require sole parent `C11_PRECLOSE_REVIEWED_COMMIT`, exact subject/scope, no source/operator/aggregate drift.

- [ ] **Step 5c: Freeze and validate the final audit packet**

Freeze and validate `.agent-state/runs/20260814-stage-d-e4-task14-c11-close-r0/role-review/final-audit` at high risk.

- [ ] **Step 5d: Obtain the independent final audit**

Obtain independent Authority/Aggregate/Close/Recovery/Security audit PASS `0/0/0`. This audit records facts and grants no action.

- [ ] **Step 5e: Derive and validate the audit-only handoff**

Derive and validate Task 14 `handoff.json` for audit only. The exact terminal sentence is: **mandatory final STOP: Formal, M1, M2, DEP, probation, production, another Screen action, another close, repair, retry, and every unlisted external action remain blocked.**

---
