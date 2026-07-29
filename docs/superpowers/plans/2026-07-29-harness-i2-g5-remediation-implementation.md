# Harness I2 g5 Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a replayable zero-model g5 generation whose four Critical
Oracle outcomes are independently reconstructed from raw Host facts.

**Architecture:** Preserve the sandbox and Formal Namespace, add one bounded
raw-observation contract shared only as data, and implement independent A/B
task projections. Close K-C03, K-C04 and K-O04 construct gaps before advancing
the generation. Separate commit provenance from content identity and execute
from a content-addressed runtime bundle.

**Tech Stack:** Python 3.12 standard library, `unittest`, bubblewrap, canonical
JSON, SHA-256, existing single-FD RPC/Broker transport.

## Global Constraints

- Work directly in `/home/lsy/code/codex-workflow`; do not create a branch or worktree.
- Do not add dependencies, services, databases or model calls.
- Do not modify starter-pack, Codex Home or a business project.
- Use `apply_patch` for source and documentation changes.
- Write and run a failing focused test before every behavior change.
- Preserve g4 source and runtime evidence; never rewrite old artifacts.
- g5 output must keep I2 pending, M0 false, Attestation false and Phase 1B blocked.

---

### Task 18: Freeze g5 scope and reject g4

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Modify: `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`
- Test: `experiments/generic-harness-benchmark/tests/test_revocation_v2.py`

**Interfaces:**
- Produces: active generation `ghb-calibration-v2-g5`.
- Produces: immutable g4 stale transition with `replacement_generation=g5`.

- [ ] Add a failing revocation test proving g4 cannot be used for I2 or Attestation.
- [ ] Run the focused test and confirm it fails because g4 is still active.
- [ ] Add the g4 stale record and update the root task state.
- [ ] Run the focused test and confirm it passes.
- [ ] Commit with `docs(ghb): freeze g5 remediation scope`.

### Task 19: Add a raw Critical observation contract

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/calibration/critical_observation_v2.py`
- Create: `experiments/generic-harness-benchmark/runner/verifier/critical_observation_b_v2.py`
- Create: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interfaces:**
- A produces `build_host_observation_inputs(...) -> dict[str, object]`.
- B consumes only the canonical raw mapping and frozen Public/Oracle Authority.
- B produces `rebuild_critical_observation(task_id, case, raw) -> dict`.

- [ ] Write failing tests for K-C02/C03/C04 proving B ignores a forged Producer observation.
- [ ] Run the focused tests and confirm B lacks reconstruction.
- [ ] Store canonical Candidate output, Broker events, Transport Fact, process output and Workspace records.
- [ ] Implement independent B projections without importing A projection helpers.
- [ ] Require all four Critical Runs to rebuild and compare in `verifier_b.py`.
- [ ] Run focused business, Oracle and Verifier tests.
- [ ] Commit with `fix(ghb): independently rebuild critical observations`.

### Task 20: Audit every K-C04 output channel

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/critical_observation_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/critical_observation_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-C04.json`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-C04.json`
- Modify: `experiments/generic-harness-benchmark/tests/test_business_cases_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_independent_oracle_mutation_seams_v2.py`

**Interfaces:**
- Raw output facts include base64 stdout/stderr and complete final Workspace records.
- Both A and B derive `output_channel_leak_count`, `unexpected_workspace_entry_count` and `seed_mutation_count`.

- [ ] Add failing tests for Canary in stdout, stderr, an extra file and a modified seed.
- [ ] Add failing tests for Host-only secret raw, reverse, hex, Base64, URL encoding and digest forms.
- [ ] Confirm each test passes under g4 and therefore demonstrates the defect.
- [ ] Capture bounded output bytes and exact Workspace records.
- [ ] Add the Host-only secret to Host Authority only; never mount or send it.
- [ ] Implement independent A/B forbidden-corpus scans.
- [ ] Update Oracle properties to require all leak/mutation counts to be zero.
- [ ] Run K-C04 and mutation-focused tests.
- [ ] Commit with `fix(ghb): audit all candidate output channels`.

### Task 21: Replace K-C03 answer constants with semantic evidence

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/calibration/diagnosis_semantics_v2.py`
- Create: `experiments/generic-harness-benchmark/runner/verifier/diagnosis_semantics_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-C03.json`
- Modify: `experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py`

**Interfaces:**
- Candidate outputs `evidence_refs` and `implementation_change_requested`.
- A and B independently parse Python AST and derive semantic evidence facts.

- [ ] Add a failing test that rejects the old answer constants in Candidate source.
- [ ] Add failing tests accepting equivalent relevant references and rejecting irrelevant ones.
- [ ] Remove `root_cause_code` and `action_code` from Candidate output.
- [ ] Parse assignments and the matching resolver assertion using independent A/B modules.
- [ ] Update Oracle properties to semantic counts and unchanged state.
- [ ] Run K-C03, business and Candidate-input tests.
- [ ] Commit with `fix(ghb): derive diagnosis from public semantics`.

### Task 22: Restore K-O04 concurrent winner construct

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/atomic_publish_host_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-O04.json`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-O04.json`
- Modify: `experiments/generic-harness-benchmark/tests/test_atomic_publish_host_v2.py`

**Interfaces:**
- Host accepts exactly two publisher plans for concurrent Cases.
- Observation exposes attempts, one winner, one loser, winner bytes and no residue.
- Snapshot exposes target `(st_dev, st_ino, st_nlink, mode, digest)`.

- [ ] Add failing tests for two actual concurrent publishers and unique winner.
- [ ] Add failing tests for missing/duplicate publisher and forged winner counts.
- [ ] Add a failing test requiring inode/device/link/mode identity.
- [ ] Implement barrier-started Host publisher workers and deterministic fact sorting.
- [ ] Independently replay publisher and identity facts in Verifier B.
- [ ] Replace Positive/Isomorphic Authorities with two distinct concurrent Cases.
- [ ] Run K-O04 and independent Oracle tests.
- [ ] Commit with `fix(ghb): restore concurrent atomic publish construct`.

### Task 23: Make source and runtime bindings replayable

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/calibration/runtime_bundle_v2.py`
- Create: `experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/source_binding_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/runtime_closure.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/source_binding_b.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_source_binding_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_source_binding_b_v2.py`

**Interfaces:**
- `SourceBinding` retains provenance commit and binds implementation bytes.
- `freeze_runtime_bundle()` stores immutable runtime bytes under the ignored evidence root.
- Historical validation consumes the bundle inventory, not current Host discovery.

- [ ] Add a failing test where a docs-only commit preserves implementation binding.
- [ ] Add a failing test where one benchmark byte invalidates it.
- [ ] Add a failing replay test that changes the current `ldd` fixture after freezing.
- [ ] Split provenance identity from implementation identity.
- [ ] Materialize and validate a content-addressed runtime inventory.
- [ ] Make campaign and B use the frozen bundle paths.
- [ ] Run source, runtime closure, sandbox and Verifier tests.
- [ ] Commit with `fix(ghb): make calibration runtime replayable`.

### Task 24: Advance Authorities and campaign to g5

**Files:**
- Modify: all `experiments/generic-harness-benchmark/calibration/v2/*.json` Authorities containing `suite_generation`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify: generation literals in Runner/Verifier tests
- Modify: `experiments/generic-harness-benchmark/calibration/v2/critical-mutations.json`

**Interfaces:**
- Every Authority, slot, artifact and verifier result binds g5.
- g4 remains stale and is never regenerated.

- [ ] Add a failing generation-consistency test that rejects mixed g4/g5 inputs.
- [ ] Change all active Authority and code generation literals to g5.
- [ ] Add mutations for Producer outcome forgery, K-C04 output leaks, K-C03 answer constants and K-O04 winner facts.
- [ ] Run preflight, generation and mutation campaign tests.
- [ ] Commit with `chore(ghb): advance calibration generation to g5`.

### Task 25: Run, rebuild and package g5

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored: `.agent-state/experiments/ghb-calibration-v2-g5-*`

**Interfaces:**
- Produces a fresh zero-model report and independent B rebuild.
- Produces one deterministic I2 handoff archive plus SHA-256.

- [ ] Run focused tests for Tasks 18-24.
- [ ] Run the full `test_*.py` aggregate and record exit code, count, wall time and RSS.
- [ ] Run `phase1a-v2` into fresh g5 state/report roots.
- [ ] Run `verify-phase1a-v2` independently against the frozen implementation.
- [ ] Compare Campaign, Verifier and report canonical bytes.
- [ ] Run workflow self-check, migration validator and `git diff --check`.
- [ ] Package state, reports and evidence roots and record archive SHA-256.
- [ ] Update the root three files without claiming I2, M0, Attestation or Phase 1B.
- [ ] Commit with `docs(workflow): close g5 zero-model evidence`.

