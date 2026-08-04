# Stage-D Conditional Provider Evidence Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (\`- [ ]\`) syntax for tracking.

**Goal:** Allow a single, tightly bounded Transport Canary to proceed when OpenAI does not expose an immutable provider epoch or provider-issued catalog ID, without weakening model, executable, sandbox, source, resource, credential, or authorization bindings.

**Architecture:** Separate provider observations from local authorization. Provider epoch, provider catalog ID, provider validity dates, and usage telemetry become structured evidence with explicit availability states; they are optional for Transport Canary and required or replaced by stronger observed drift controls for Screen/Formal. The local profile validity window is not treated as provider freshness, and a short-lived single-use phase authorization remains mandatory.

**Tech Stack:** Python 3.12+, unittest, canonical JSON/SHA-256, existing Stage-D materials/authorization/manifest/live-boundary modules, Markdown state records.

## Global Constraints

- Keep protocol bound to stage-d-bridge-v1.
- Keep credential_material excluded; never read or copy credential values into artifacts.
- Preserve exact gpt-5.6-sol / high route, approved argv, executable/Home/source/config/resource digests, sandbox, and one-call/one-attempt Canary caps.
- Provider fields must use explicit available, unavailable, or operator_observed semantics; literal placeholders must not satisfy evidence gates.
- profile_validity may be long-lived administrative metadata; phase_authorization is single-use and short-lived.
- No real model call is part of this implementation or test plan.
- No Screen/Formal authorization is created by this change.

---

### Task 1: Freeze the conditional provider-evidence schema

**Files:**
- Create: docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md
- Modify: docs/evidence/20260804-ghb-stage-d-canary-materials-template.json
- Test: tools/ghb_phase1b/tests/test_materials.py

**Interfaces:**
- Produces the closed provider_observation contract consumed by the materials validator.
- Produces separate profile_validity and phase_authorization_window metadata; neither contains credentials.

- [ ] Step 1: Write failing tests

Add tests proving that a Canary materials draft accepts:

~~~python
{
    "provider_epoch": {"availability": "unavailable", "value": None,
                        "source": "openai-public-surface-does-not-expose-immutable-epoch"},
    "catalog_snapshot": {"availability": "operator_observed", "id": None,
                          "digest": "sha256:" + "0" * 64,
                          "observed_at_utc": "2026-08-04T09:26:57.138116Z"},
}
~~~

and rejects a bare string "unavailable" or a fake provider validity window used as a hard evidence claim.

- [ ] Step 2: Run the focused test to verify RED

Run:

~~~bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_materials.MaterialsTests.test_conditional_provider_observation_is_explicit
~~~

Expected: FAIL because the current endpoint artifact requires concrete provider epoch and catalog strings.

- [ ] Step 3: Specify and implement the minimal schema change

Change the endpoint artifact to stage_d_endpoint_contract_v2 and add closed objects:

~~~json
"provider_epoch": {
  "availability": "unavailable",
  "value": null,
  "source": "openai-public-surface-does-not-expose-immutable-epoch"
},
"catalog_snapshot": {
  "availability": "operator_observed",
  "id": null,
  "digest": "sha256:...",
  "observed_at_utc": "...Z"
},
"profile_validity": {
  "valid_from_utc": "...Z",
  "expires_at_utc": "...Z",
  "semantics": "local-profile-administrative-window"
}
~~~

Keep the auxiliary public URL outside the canonical endpoint artifact, or mark it explicitly auxiliary and non-authoritative. Do not allow provider validity fields to imply OpenAI backend freshness.

- [ ] Step 4: Run focused materials tests

Run:

~~~bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_materials.py' -v
~~~

Expected: all materials tests pass, including rejection of missing status/source, malformed digests, secrets, and fake literal placeholders.

- [ ] Step 5: Commit

~~~bash
git add docs/superpowers/specs docs/evidence/20260804-ghb-stage-d-canary-materials-template.json tools/ghb_phase1b/tests/test_materials.py tools/ghb_phase1b/materials.py
git commit -m "feat(stage-d): make provider evidence conditional"
~~~

### Task 2: Make authorization and manifest phase-aware

**Files:**
- Modify: tools/ghb_phase1b/authorization.py
- Modify: tools/ghb_phase1b/manifest.py
- Modify: tools/ghb_phase1b/live_boundary.py
- Test: tools/ghb_phase1b/tests/test_authorization_packet.py
- Test: tools/ghb_phase1b/tests/test_manifest.py
- Test: tools/ghb_phase1b/tests/test_live_boundary.py

**Interfaces:**
- validate_authorization_packet() accepts unavailable provider epoch only for authorization_phase == "canary" when its evidence status/source is explicit.
- Screen/Formal continue to require either provider evidence or a separately defined observable drift bundle; this plan does not authorize those phases.
- authorization_scope_digest() includes provider evidence status and the short-lived authorization window so they cannot drift after approval.

- [ ] Step 1: Write failing tests

Add tests that:

~~~python
packet = _packet()
packet["provider_epoch"] = None
packet["provider_epoch_status"] = "unavailable"
packet["provider_epoch_source"] = "openai-public-surface-does-not-expose-immutable-epoch"
packet["authorization_phase"] = "canary"
packet["authorization_scope_digest"] = authorization_scope_digest(packet)
assert validate_authorization_packet(packet)["authorization_phase"] == "canary"
~~~

Also assert that:

- a missing status/source is rejected;
- the same unavailable evidence is rejected for Screen/Formal;
- a long profile window does not replace an expired/absent phase authorization window;
- the scope digest changes when evidence status or authorization expiry changes.

- [ ] Step 2: Run focused tests to verify RED

Run:

~~~bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_manifest
~~~

Expected: FAIL because current packet and manifest require non-empty provider_epoch and have no phase-window/evidence-status fields.

- [ ] Step 3: Implement phase-aware validation

Add closed fields for provider evidence status and a UTC phase authorization window. Use None for unavailable values, never the string "unavailable" as the value. Enforce:

- Canary: unavailable provider epoch is allowed only with a recognized source and explicit status; catalog may be operator-observed or unavailable.
- Screen/Formal: unavailable provider epoch is not sufficient; leave those phases blocked unless the replacement drift bundle is present.
- All phases: exact route/digests/argv and user authorization remain mandatory.
- Canary window is single-use and bounded; profile validity is not consulted as a provider-freshness proof.

Update manifest construction/validation and live-boundary field matching so the same evidence object is bound end-to-end.

- [ ] Step 4: Run focused tests to verify GREEN

Run the same authorization, manifest, and live-boundary test commands. Expected: all pass, including legacy/missing-field rejection and exact digest drift checks.

- [ ] Step 5: Commit

~~~bash
git add tools/ghb_phase1b/authorization.py tools/ghb_phase1b/manifest.py tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/tests/test_authorization_packet.py tools/ghb_phase1b/tests/test_manifest.py tools/ghb_phase1b/tests/test_live_boundary.py
git commit -m "feat(stage-d): scope provider evidence by phase"
~~~

### Task 3: Correct state and evidence wording

**Files:**
- Modify: task_plan.md
- Modify: progress.md
- Modify: findings.md
- Modify: docs/evidence/20260804-ghb-stage-d-canary-materials-template.json
- Test: starter-pack/scripts/verify-workflow-self-check.sh (run only; modify only if an existing assertion is now factually wrong)

**Interfaces:**
- State records distinguish runtime/Authority closure from test-only benchmark changes.
- Materials template records local profile validity separately from phase authorization.

- [ ] Step 1: Write a regression check

Add a small repository test or deterministic text assertion that the current state no longer says the entire benchmark subtree is unchanged when test-only files differ, and that it still says runtime/Authority closure is unchanged.

- [ ] Step 2: Run it to verify RED

Run the focused state assertion and record the expected mismatch in the current wording.

- [ ] Step 3: Update state wording

Record:

~~~text
runtime_authority_closure_unchanged = true
benchmark_test_harness_changed = true
real_transport_canary = not_run
screen = blocked
formal = blocked
~~~

Keep model_calls = 0 and do not claim Canary readiness as a completed experiment.

- [ ] Step 4: Run repository checks

Run:

~~~bash
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
~~~

Expected: both exit 0.

- [ ] Step 5: Commit

~~~bash
git add task_plan.md progress.md findings.md docs/evidence/20260804-ghb-stage-d-canary-materials-template.json
git commit -m "docs(workflow): clarify stage-d evidence boundaries"
~~~

### Task 4: Recompute source-bound evidence and stop before live execution

**Files:**
- Modify: progress.md
- Modify: findings.md
- Create: docs/evidence/20260804-ghb-stage-d-conditional-evidence-review.md

**Interfaces:**
- Produces the new source digest and a non-authorizing review record.
- Does not create a live authorization packet or call OpenAI.

- [ ] Step 1: Run the complete local verification

Run:

~~~bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' -v
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
~~~

- [ ] Step 2: Recompute and record source closure

Use the repository's existing frozen-input helper to record the new Stage-D source digest and explicitly mark the prior source-bound review as stale because the validator/authorization implementation changed.

- [ ] Step 3: Verify no live authorization or model call exists

Check that no credential values, authorization packet, phase scope digest, or live receipt was added; retain model_calls = 0 and real_transport_canary = not_run.

- [ ] Step 4: Commit

~~~bash
git add docs/evidence/20260804-ghb-stage-d-conditional-evidence-review.md progress.md findings.md
git commit -m "docs(workflow): record conditional provider evidence review"
~~~

After this plan, request a fresh source-bound review. Only after that review and a separate explicit user authorization should a single Transport Canary be prepared.
