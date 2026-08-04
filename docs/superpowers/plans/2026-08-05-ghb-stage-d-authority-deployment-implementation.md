# Stage-D Completion Authority Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the external Completion Authority prerequisite into a deterministic, source-bound deployment probe and redacted evidence contract without weakening the live Canary gate.

**Architecture:** The repository remains a client and verifier, not the production service supervisor. A fixed deployment contract describes the operator-owned Unix socket, service identity pins, socket-access group, key pin, and ledger identity. A probe consumes that contract through `ExternalCompletionAuthority`, exercises probe/prepare/commit/verify/abort and rejection cases, and emits only redacted facts. Missing service, wrong identity, or unavailable OS privileges are explicit `blocked` outcomes and never authorize a Canary.

**Tech Stack:** Python 3 standard library, JSON canonicalization, Unix sockets, existing `ExternalCompletionAuthority`, unittest, tracked JSON/Markdown evidence.

## Global Constraints

- Do not read or persist API credentials, provider responses, or raw provider stderr.
- Do not call the Provider, Transport Canary, Screen, or Formal from this plan.
- Do not install a process-local completion authority or use a fake authority in a live-readiness artifact.
- A deployment PASS requires a real separate process and pinned UID/GID/key/socket/ledger facts.
- The current runtime binding remains `f01b574068b957a5a33e6c3920fe0fcf60232c46`; source digest remains `sha256:960e998da96450df92e682a387d1d59f388473011291636d0fe56a3be5917864` until runtime code changes.
- Every implementation change follows a red test, minimal implementation, green test, then source-bound receipt refresh.

---

### Task 1: Freeze the deployment contract schema

**Files:**
- Create: `tools/ghb_phase1b/authority_deployment.py`
- Create: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Modify: `tools/ghb_phase1b/__init__.py` only if explicit exports are required

**Interfaces:**
- `AuthorityDeploymentContract.from_mapping(value: Mapping[str, object]) -> AuthorityDeploymentContract`
- `AuthorityDeploymentContract.canonical_bytes() -> bytes`
- `AuthorityDeploymentContract.digest() -> str`
- `AuthorityDeploymentContract.validate_local_shape() -> None`

- [ ] **Step 1: Write failing tests** for closed fields, absolute socket/pin paths, non-negative integer UID/GID pins, `0660` socket mode, non-empty key/ledger identity digests, and rejection of credentials or arbitrary endpoint overrides.
- [ ] **Step 2: Run the focused test file** and confirm it fails because the contract type is absent.
- [ ] **Step 3: Implement the minimal frozen dataclass and canonical digest** using the repository's existing digest primitive; preserve `provider_epoch` as evidence metadata only and do not make it a deployment prerequisite.
- [ ] **Step 4: Run focused tests** and confirm all contract cases pass.
- [ ] **Step 5: Commit** with `feat(ghb): freeze authority deployment contract`.

### Task 2: Implement the read-only deployment probe

**Files:**
- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Create: `tools/ghb_phase1b/authority_deployment_cli.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`

**Interfaces:**
- `run_authority_deployment_probe(contract: AuthorityDeploymentContract, *, output_path: Path | None = None) -> Mapping[str, object]`
- `probe_result` fields: `status`, `probe`, `prepare_commit_verify`, `prepare_abort`, `restart_replay`, `rejection_matrix`, `source_digest`, `contract_digest`, `redaction_status`.

- [ ] **Step 1: Write failing tests** proving a missing socket is `blocked`, a malformed response is `blocked`, a real positive protocol sequence records `probe/prepare/commit/verify`, and an abort sequence records `prepare/abort` without issuing a Provider call.
- [ ] **Step 2: Run tests** and confirm the probe function is absent.
- [ ] **Step 3: Implement the probe** by constructing only the pinned `ExternalCompletionAuthority`; never accept socket/key paths from an unbound request or environment variable. Use non-secret synthetic bindings/payloads, record only digests and boolean outcomes, and classify all `GenerationTerminationError`/OS errors as `blocked` with a redacted reason code.
- [ ] **Step 4: Add CLI** with `--contract`, `--output`, and an explicit `--restart-replay` observation mode. The CLI must refuse `--provider`, credential paths, arbitrary socket overrides, and any authorization field.
- [ ] **Step 5: Run focused tests** and confirm positive protocol and all fail-closed paths pass.
- [ ] **Step 6: Commit** with `feat(ghb): add read-only authority deployment probe`.

### Task 3: Add the real-identity rejection matrix

**Files:**
- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Create: `docs/evidence/20260805-ghb-stage-d-authority-deployment-evidence-template.json`

**Interfaces:**
- `evaluate_rejection_matrix(contract, observed) -> Mapping[str, object]`
- Required cases: wrong service UID, wrong socket-access GID, wrong peer UID/GID, wrong key pin, writable pin, socket mode not `0660`, replaceable parent, ledger chain drift, and service restart replay.

- [ ] **Step 1: Write failing tests** for every rejection row and for the invariant that any missing row leaves overall deployment status `blocked`.
- [ ] **Step 2: Run tests** and confirm the matrix is incomplete.
- [ ] **Step 3: Implement deterministic row matching** against observed non-secret metadata and probe error codes; do not infer success from a client-written label.
- [ ] **Step 4: Add the redacted evidence template** with `operator_supplied`, `locally_verified`, `not_available`, and `blocked` states; prohibit secrets, raw ledger content, and authorization fields.
- [ ] **Step 5: Run focused tests** and confirm missing/contradictory rows fail closed.
- [ ] **Step 6: Commit** with `test(ghb): require authority identity rejection matrix`.

### Task 4: Integrate the deployment gate into readiness and handoff

**Files:**
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/materials.py`
- Modify: `tools/ghb_phase1b/tests/test_readiness_manifest.py`
- Modify: `tools/ghb_phase1b/tests/test_materials.py`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Readiness remains `prepared-not-authorized` until deployment evidence has `status=pass` and all required rejection rows are independently observed.
- Hard stops must include the external Authority deployment and cross-UID/GID matrix.

- [ ] **Step 1: Write failing tests** showing a readiness manifest cannot become authorizable from a local protocol test, an incomplete deployment template, or a process-local signer.
- [ ] **Step 2: Run tests** and confirm the current readiness validator lacks the new field.
- [ ] **Step 3: Add a non-authorizing `authority_deployment_evidence` reference** and make the validator require it only for live Canary admission, not for zero-model readiness.
- [ ] **Step 4: Update root state** so current runtime/source/test bindings remain explicit and the next action is the deployment probe, not a Provider call.
- [ ] **Step 5: Run the focused tests and root self-check**.
- [ ] **Step 6: Commit** with `gate(ghb): require external authority deployment evidence`.

### Task 5: Run local zero-model validation and source-bound review

**Files:**
- Update generated: `docs/evidence/20260805-ghb-stage-d-authority-deployment-evidence.json`
- Update generated: `docs/evidence/20260805-ghb-stage-d-e2-readiness-manifest.json`
- Update generated: `docs/evidence/20260805-ghb-stage-d-test-receipt.json`
- Update: `task_plan.md`, `findings.md`, `progress.md`

- [ ] **Step 1: Run the focused authority probe in the current environment.** If no operator-owned socket exists or OS identity changes are unavailable, record `blocked` and the exact non-secret reason; do not create a fake PASS.
- [ ] **Step 2: Run the full frozen suite, compileall, diff-check, readiness validator, and workflow self-check.** Preserve the skipped Codex/bubblewrap probe if the frozen PATH still cannot expose it.
- [ ] **Step 3: Bind all evidence to the final runtime/source/test digests and commit/push.**
- [ ] **Step 4: Ask `gpt-5.6-sol/max` to independently review the exact remote SHA, with no Provider or credential access.
- [ ] **Step 5: Only if the reviewer reports PASS and the deployment evidence is truly external, prepare the one-time e2 Canary authorization. Otherwise keep Canary blocked and continue the next concrete remediation.

### Task 6: Controlled live progression after independent PASS

**Files:** existing `tools/ghb_phase1b/transport_canary.py`, `coordinator.py`, SAP and evidence templates

- [ ] **Step 1: Obtain/record the exact user authorization packet for one Sol/high Canary.** The packet must be single-use and bound to the reviewed SHA, source digest, runtime contract, endpoint contract, Home digest, and Authority evidence digest.
- [ ] **Step 2: Run exactly one Canary in its own root.** No Screen/Formal calls are allowed in this task.
- [ ] **Step 3: Have `gpt-5.6-sol/max` review the redacted Canary result.** A failure terminates the generation and is not retried.
- [ ] **Step 4: If and only if Canary succeeds, freeze Provider drift evidence and a new Screen SAP, then request separate authorization for up to 40 Screen trials.
- [ ] **Step 5: Independently review Screen, then separately authorize up to 120 Formal trials; only a successful Formal supports the narrow M1 claim.

