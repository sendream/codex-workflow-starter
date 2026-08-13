# Stage-D e4 Pre-switch Restoration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore the reviewed current Task12P source to a real e3 pre-switch public state, refreeze it, perform one
real staged e3→e4 Task9 switch, independently bind and remotely review that source, and close the fresh local source
gate before handing control to the existing Task12–15 contracts.

**Architecture:** One selective test-first restoration changes only 11 public assignments and their nine existing
test-oracle modules; it preserves all Task12P additions. Separate reviewed docs-only commits provide the direct-parent
scope bases for Task8.8 and Task9, while the reviewed restoration commit is only Task8.8's raw Git-object source.
Task9 stages the real final runtime/test bytes before building four artifacts into a fresh directory; a separate
validator checks those bytes before `apply_patch` replaces the tracked artifacts. Task10 and Task11 then bind, review,
push and remotely verify the immutable Task9 source; a final fresh exact-871 gate hands off to the already-authoritative
Task12–15 plan without rewriting it.

**Tech Stack:** Python 3 standard library, `unittest`, Git commit/tree/blob plumbing, canonical JSON/SHA-256,
POSIX temporary directories, shell scope oracles, existing workflow validators.

**Spec:** `docs/superpowers/specs/2026-08-13-stage-d-e4-preswitch-restoration-design.md`

## Global Constraints

- The reviewed authoring base is exact commit
  `fe430dc3ffa93172a7b064cb91f75ac7189d101a` / tree
  `951ff049763a3b0fa671d8223d2440c1aab9b88c`. The implementation-plan/amendment commit must be its exact
  single parent successor and is not implementation authority until one fresh no-context Spec/Plan/Quality review
  returns PASS with Critical/High/Medium `0/0/0`.
- After that review only, the reviewed amendment identity is both
  `PLAN_REVIEW_TARGET_COMMIT/TREE` and `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE`. The restoration commit's exact
  sole parent is that commit. No future OID is guessed in tracked content.
- The current secure Task12P prerequisite is exact commit
  `83dc88c289184683b61981b6b3313d9cb9ef605f` / tree
  `2bc32d620e15c432a1f1f5e41c595457dccdc65b`, subject
  `fix(stage-d): close Task12P final review findings`, fresh reviewed `0/0/0`. Every post-Task9 Task12P function,
  test method and security fix remains present.
- Do not create a branch or `git worktree`. Temporary independent clones required by Task10/Task11 are ordinary
  `mktemp -d` clones outside the repository, not Git worktrees. Do not add a dependency.
- Use `apply_patch` for every persistent tracked source, test, artifact, evidence or root-state edit. Generators may
  write only to fresh temporary directories; their output reaches tracked files only through `apply_patch` and an
  immediate byte-for-byte comparison.
- Task 1–6 and Task 8 perform zero network, push, host/Home, real Authority/socket, provider/API/model, Canary,
  Screen, Formal, sudo or deletion actions. Task 7 alone may perform the already-authorized exact non-force push and
  remote read/review. No task installs a packet or performs Task12.
- Production/tests/artifacts/generator/verifier/starter-pack/benchmark are protected-zero except in the exact task
  allowlist that names them. No no-op, comment-only, whitespace-only, formatting-only or metadata-only changed path
  may satisfy an exact scope.
- Root `task_plan.md`, `findings.md` and `progress.md` remain each strictly below `36000` bytes; their snapshot remains
  `complete` and their lifecycle stays truthful for the phase. Strict traceability remains `17/17/17`.
- The nine restoration modules, in this exact loader order, are
  `test_generation_contract`, `test_auth_route`, `test_authorization_packet`, `test_manifest`,
  `test_live_boundary`, `test_coordinator`, `test_egress_integration`,
  `test_stage_d_security_regressions` and `test_transport_canary`. Their leaf counts are exactly
  `10,21,40,27,32,35,8,20,74`; total and unique count are `267`; the LF-terminated loader-order FQN preimage SHA-256
  is `fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb`.
- The full Stage-D discovery inventory remains exact `871` with exact `skipped=2`. Restoration and Task8.8 use
  separately reviewed phase sentinels because the old Task9 artifacts are stale. Task9 and the final full0 gate must
  have exit `0` with no sentinel exception.
- Milestone review convergence is one initial review plus at most two fix rereviews. A finding must cite this approved
  spec or an explicit security/correctness constraint; repeated findings verify closure only. A third failure narrows
  scope or reports a concrete blocker. Documentation checks are one combined gate; non-blocking wording becomes debt.
  Security, external effects, data integrity and any future sudo-deletion child review remain hard gates.
- The user's complete objective remains Task15: separately gated Task12 release, Task13 Canary, Task14
  risk/issuance authorization, Task15 Screen40 review, then mandatory STOP. Finishing Task8.8, Task9, Task10, Task11 or
  local refreeze is not completion of the overall objective.

## File and identity map

| unit | responsibility |
|---|---|
| Exact restoration 7 production paths | Hold only the 11 public e3/e4 assignment identities |
| Exact restoration 9 test modules | Hold the phase-specific public-selector oracles without adding/removing/renaming a `test_*` method |
| `frozen_inputs.py` plus four independent hardening/test/verifier files | Reject any one of the exact four selector owners whose raw bytes do not change |
| Task8.8 six-field artifact | Bind the reviewed restoration tree's 11 owner blobs without Task8.8 own identity |
| Task9 generator | Build four canonical records from the real staged tree into a fresh empty directory |
| `test_task9_freeze.py` | Independently rebuild Task9 records without trusting the generator object |
| Task10 verifier | Independently parse Git objects and bind the Task9 parent freeze, Task8.8 baseline and three digests |
| Task10 evidence/review records | Make the source eligible to request the separately authorized push |
| Task11 remote-review record | Bind the exact pushed source in a sole-parent exact-one-path status-`M` child |
| Root three | Carry current authority and review handoff only; never become packet provenance |

Future identities are resolved only after their commit and fresh review:

| parameter | exact meaning |
|---|---|
| `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE` | reviewed plan/amendment commit and restoration direct parent |
| `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE` | reviewed restoration; Task8.8 raw-object source only |
| `TASK8_8_SCOPE_BASE_COMMIT/TREE` | reviewed docs-only Task8.8 direct parent |
| `TASK8_8_REVIEWED_COMMIT/TREE` | reviewed Task8.8; Task9 evidence baseline |
| `TASK9_SCOPE_BASE_COMMIT/TREE` | reviewed docs-only Task9 direct parent |
| `TASK9_FREEZE_COMMIT/TREE` | reviewed Task9 final source/freeze |
| `TASK10_EVIDENCE_COMMIT/TREE` | Task9's exact child evidence commit |
| `TASK10_REVIEWED_SOURCE_COMMIT/TREE` | reviewed local source commit that Task11 pushes |
| `TASK11_REVIEW_COMMIT/TREE` | evidence-only remote-review child; never the executed source |

Every task uses this identity oracle with its own named pair:

```bash
set -euo pipefail
require_commit_tree() {
  local commit_name="$1" tree_name="$2"
  local commit_value tree_value
  commit_value="${!commit_name}"
  tree_value="${!tree_name}"
  test "${#commit_value}" -eq 40
  test "${#tree_value}" -eq 40
  test "$(git rev-parse --verify "$commit_value^{commit}")" = "$commit_value"
  test "$(git rev-parse "$commit_value^{tree}")" = "$tree_value"
}
```

Expected: exit `0`. An unset, abbreviated, uppercase, mismatched or non-commit value stops before any edit.

Every docs/scope checkpoint runs this exact local workflow preflight before requesting its fresh review:

```bash
set -euo pipefail
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-traceability.py \
  --root . --task-plan task_plan.md --progress progress.md \
  --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-review-authorization.py \
  --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-reviewer-assessment.py \
  --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json
PYTHONDONTWRITEBYTECODE=1 bash \
  starter-pack/scripts/verify-workflow-self-check.sh --root-state
wc -c task_plan.md findings.md progress.md
test "$(wc -c < task_plan.md)" -lt 36000
test "$(wc -c < findings.md)" -lt 36000
test "$(wc -c < progress.md)" -lt 36000
git diff --check
```

Expected: every command exits `0`, traceability reports `17/17/17`, current snapshot is `complete` with truthful
`design` lifecycle, and all three byte checks pass. The final `--all` wrapper is reserved for Task 8's final source
handoff gate so intermediate docs reviews remain bounded.

All ignored raw logs, hashes, exact FQN lists and review packets live under
`.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/`. They are evidence/handoff only and never seed a
tracked artifact.

---

### Task 1: Selectively restore the reviewed current source to the e3 pre-switch state

**Files:**

- Modify production:
  `tools/ghb_phase1b/generation_contract.py`,
  `tools/ghb_phase1b/auth_route.py`,
  `tools/ghb_phase1b/authorization.py`,
  `tools/ghb_phase1b/manifest.py`,
  `tools/ghb_phase1b/live_boundary.py`,
  `tools/ghb_phase1b/coordinator.py`,
  `tools/ghb_phase1b/transport_canary.py`
- Modify tests:
  `tools/ghb_phase1b/tests/test_generation_contract.py`,
  `tools/ghb_phase1b/tests/test_auth_route.py`,
  `tools/ghb_phase1b/tests/test_authorization_packet.py`,
  `tools/ghb_phase1b/tests/test_manifest.py`,
  `tools/ghb_phase1b/tests/test_live_boundary.py`,
  `tools/ghb_phase1b/tests/test_coordinator.py`,
  `tools/ghb_phase1b/tests/test_egress_integration.py`,
  `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`,
  `tools/ghb_phase1b/tests/test_transport_canary.py`
- Modify authority/status: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `restoration-fqn-inventory.txt`, `restoration-red.log`,
  `restoration-green.log`, `restoration-full-sentinel.log`, `restoration-report.md`

**Interfaces:**

- Consumes: reviewed exact `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE` at clean `HEAD`.
- Produces: `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE` after commit
  `fix(stage-d): restore pre-switch e3 selectors` and fresh Spec/Quality `0/0/0`.
- Preserves: exact 267 FQNs, every Task12P symbol/test body outside the named oracle hunks, all old Task8.8/Task9
  artifacts as stale bytes, and all external-effect counters at zero.

- [ ] **Step 1: Prove the reviewed base, clean state, exact inventory and protected zero**

Run:

```bash
set -euo pipefail
require_commit_tree TASK9_RESTORATION_SCOPE_BASE_COMMIT TASK9_RESTORATION_SCOPE_BASE_TREE
test "$(git rev-parse HEAD)" = "$TASK9_RESTORATION_SCOPE_BASE_COMMIT"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
test "$(git rev-parse 83dc88c289184683b61981b6b3313d9cb9ef605f^{tree})" \
  = 2bc32d620e15c432a1f1f5e41c595457dccdc65b
git diff --exit-code 83dc88c289184683b61981b6b3313d9cb9ef605f \
  "$TASK9_RESTORATION_SCOPE_BASE_COMMIT" -- tools/ghb_phase1b \
  docs/superpowers/evidence docs/superpowers/scripts docs/evidence \
  starter-pack experiments/generic-harness-benchmark

report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
mkdir -p "$report_dir"
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY' \
  >"$report_dir/restoration-fqn-inventory.txt"
import hashlib
import unittest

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

identifiers = []
counts = []
loader = unittest.TestLoader()
for module in modules:
    current = [test.id() for test in leaves(loader.loadTestsFromName(module))]
    counts.append(len(current))
    identifiers.extend(current)
preimage = "".join(f"{identifier}\n" for identifier in identifiers).encode("utf-8")
assert counts == [10, 21, 40, 27, 32, 35, 8, 20, 74], counts
assert len(identifiers) == len(set(identifiers)) == 267
assert hashlib.sha256(preimage).hexdigest() == (
    "fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb"
)
for identifier in identifiers:
    print(identifier)
print("counts=10,21,40,27,32,35,8,20,74")
print("total=267 unique=267")
print("sha256=fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb")
PY
tail -3 "$report_dir/restoration-fqn-inventory.txt"
```

Expected: clean exact reviewed base; no protected source/artifact drift from the full prerequisite OID above; the final three lines show
the exact counts, `267/267` and the approved SHA-256. Any mismatch stops before editing tests.

- [ ] **Step 2: Use `apply_patch` to make only the nine existing test oracles require the e3 assignments**

Keep every method name and every unrelated assertion. Replace only the phase-specific assertion fragments with the
following actual bodies/targets:

```python
# test_generation_contract.py
def test_e4_is_the_only_live_sol_high_generation(self) -> None:
    self.assertEqual(LIVE_SOL_HIGH_GENERATION, E3_SOL_HIGH_GENERATION)
    self.assertEqual(
        LIVE_SOL_HIGH_GENERATION,
        "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
    )
    self.assertEqual(
        validate_live_generation_name(LIVE_SOL_HIGH_GENERATION),
        LIVE_SOL_HIGH_GENERATION,
    )
    with self.assertRaises(ValueError):
        validate_live_generation_name(E4_SOL_HIGH_GENERATION)

# test_authorization_packet.py
def test_public_authorization_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import authorization
    self.assertIs(
        authorization.validate_authorization_packet,
        authorization.validate_historical_e3_authorization_packet_v1,
    )

# test_manifest.py
def test_public_manifest_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import manifest as manifest_module
    self.assertIs(
        manifest_module.validate_manifest,
        manifest_module.validate_historical_e3_manifest_v1,
    )

# test_live_boundary.py
def test_public_live_boundary_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import live_boundary as boundary_module
    self.assertIs(
        boundary_module.validate_live_boundary,
        boundary_module.validate_historical_e3_live_boundary_v1,
    )

# test_coordinator.py
def test_public_screen_selector_is_exact_e4_v3(self) -> None:
    from tools.ghb_phase1b import coordinator as coordinator_module
    self.assertIs(
        coordinator_module.run_screen,
        coordinator_module.run_historical_e3_screen_locked_v1,
    )
```

In
`AuthRouteTests.test_reopened_historical_apis_keep_exact_signatures_and_future_selector_split`, retain the signature
matrix and future in-memory e4 simulation, but make its initial on-disk assertions exactly:

```python
self.assertEqual(
    (
        route_module.AUTH_ROUTE_RECORD_TYPE,
        route_module.AUTH_ROUTE_CONTRACT_ID,
        route_module.AUTH_ROUTE_EXPERIMENT_GENERATION,
    ),
    (
        "stage_d_auth_egress_route_contract_v1",
        "stage-d-chatgpt-route-v1",
        generation_module.E3_SOL_HIGH_GENERATION,
    ),
)
self.assertIs(
    route_module.build_auth_route_contract,
    route_module.build_historical_e3_auth_route_contract_v1,
)
self.assertIs(
    route_module.validate_auth_route_contract,
    route_module.validate_historical_e3_auth_route_contract_v1,
)
self.assertIs(
    authorization_module.validate_authorization_packet,
    authorization_module.validate_historical_e3_authorization_packet_v1,
)
self.assertIs(
    manifest_module.validate_manifest,
    manifest_module.validate_historical_e3_manifest_v1,
)
self.assertIs(
    boundary_module.validate_live_boundary,
    boundary_module.validate_historical_e3_live_boundary_v1,
)
self.assertIs(
    coordinator_module.run_screen,
    coordinator_module.run_historical_e3_screen_locked_v1,
)
self.assertIs(
    transport_module.run_transport_canary,
    transport_module.run_historical_e3_transport_canary_v2,
)
```

Make the two egress methods and the one security method require e3:

```python
# test_egress_integration.py
def test_e4_transport_runner_is_the_exact_live_selector(self) -> None:
    self.assertIs(
        transport_canary_module.run_transport_canary,
        transport_canary_module.run_historical_e3_transport_canary_v2,
    )
    self.assertEqual(
        tuple(
            inspect.signature(
                transport_canary_module.run_historical_e3_transport_canary_v2
            ).parameters
        ),
        ("adapter", "permit", "root", "experiment_generation", "source_root"),
    )

def test_live_integration_generation_is_exact_e4(self) -> None:
    from tools.ghb_phase1b.generation_contract import (
        E3_SOL_HIGH_GENERATION,
        E4_SOL_HIGH_GENERATION,
        LIVE_SOL_HIGH_GENERATION,
    )
    self.assertEqual(LIVE_SOL_HIGH_GENERATION, E3_SOL_HIGH_GENERATION)
    self.assertNotEqual(LIVE_SOL_HIGH_GENERATION, E4_SOL_HIGH_GENERATION)

# test_stage_d_security_regressions.py
def test_e4_permit_work_selects_live_generation_e4(self) -> None:
    from tools.ghb_phase1b import generation_contract
    self.assertEqual(
        generation_contract.LIVE_SOL_HIGH_GENERATION,
        generation_contract.E3_SOL_HIGH_GENERATION,
    )
    self.assertNotEqual(
        generation_contract.LIVE_SOL_HIGH_GENERATION,
        generation_contract.E4_SOL_HIGH_GENERATION,
    )
```

Finally, in
`TransportCanaryTests.test_transport_runners_have_exact_generation_specific_interfaces` replace only the two alias
identity assertions:

```python
self.assertIs(current, historical)
self.assertIsNot(current, e4)
```

Expected: `git diff --name-only` is exactly the nine test modules; the inventory command still has the same counts and
hash. The historical-looking method names remain unchanged intentionally because renaming would violate the frozen
FQN inventory.

- [ ] **Step 3: Capture the true test-only RED before any production byte changes**

Run:

```bash
set -euo pipefail
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
printf '%s\n' \
  tools/ghb_phase1b/tests/test_generation_contract.py \
  tools/ghb_phase1b/tests/test_auth_route.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py \
  tools/ghb_phase1b/tests/test_manifest.py \
  tools/ghb_phase1b/tests/test_live_boundary.py \
  tools/ghb_phase1b/tests/test_coordinator.py \
  tools/ghb_phase1b/tests/test_egress_integration.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py \
  tools/ghb_phase1b/tests/test_transport_canary.py | sort >"$report_dir/restoration-red-paths.expected"
git diff --name-only "$TASK9_RESTORATION_SCOPE_BASE_COMMIT" -- | sort \
  >"$report_dir/restoration-red-paths.actual"
diff -u "$report_dir/restoration-red-paths.expected" \
  "$report_dir/restoration-red-paths.actual"
LC_ALL=C git diff --binary --full-index --no-ext-diff \
  "$TASK9_RESTORATION_SCOPE_BASE_COMMIT" -- \
  tools/ghb_phase1b/tests/test_generation_contract.py \
  tools/ghb_phase1b/tests/test_auth_route.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py \
  tools/ghb_phase1b/tests/test_manifest.py \
  tools/ghb_phase1b/tests/test_live_boundary.py \
  tools/ghb_phase1b/tests/test_coordinator.py \
  tools/ghb_phase1b/tests/test_egress_integration.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py \
  tools/ghb_phase1b/tests/test_transport_canary.py \
  >"$report_dir/restoration-test-only.patch"
sha256sum "$report_dir/restoration-test-only.patch"

set +e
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
  >"$report_dir/restoration-red.log" 2>&1
red_exit=$?
set -e
printf 'RED exit=%s\n' "$red_exit"
sha256sum "$report_dir/restoration-red.log"
test "$red_exit" -ne 0
```

Expected: behavior failures, not import/syntax/fixture/environment errors. The complete actual failure/error set is
recorded in the ignored report. It must include these exact named witnesses:

```text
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

The report maps every production path to at least one witness and records exact zero counters for socket,
subprocess/Adapter, Authority, provider, network and model effects. Before production edit, verify raw blobs for all
seven production paths, the old Task8.8 artifact, four Task9 artifacts, Task9 generator, Task10 verifier,
starter-pack and benchmark equal the scope base.

- [ ] **Step 4: Use `apply_patch` for the minimal inverse—exactly 11 production assignments**

Apply exactly:

```python
# tools/ghb_phase1b/generation_contract.py
LIVE_SOL_HIGH_GENERATION = E3_SOL_HIGH_GENERATION

# tools/ghb_phase1b/auth_route.py
AUTH_ROUTE_RECORD_TYPE = "stage_d_auth_egress_route_contract_v1"
AUTH_ROUTE_CONTRACT_ID = "stage-d-chatgpt-route-v1"
AUTH_ROUTE_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
build_auth_route_contract = build_historical_e3_auth_route_contract_v1
validate_auth_route_contract = validate_historical_e3_auth_route_contract_v1

# tools/ghb_phase1b/authorization.py
validate_authorization_packet = validate_historical_e3_authorization_packet_v1

# tools/ghb_phase1b/manifest.py
validate_manifest = validate_historical_e3_manifest_v1

# tools/ghb_phase1b/live_boundary.py
validate_live_boundary = validate_historical_e3_live_boundary_v1

# tools/ghb_phase1b/coordinator.py
run_screen = run_historical_e3_screen_locked_v1

# tools/ghb_phase1b/transport_canary.py
run_transport_canary = run_historical_e3_transport_canary_v2
```

Do not change imports, function bodies, signatures, schemas, Task12P seams, deep e4 functions, Authority, ledger,
adapter or any other constant.

Expected: the changed production set is exact seven and a hunk audit finds exactly `1+5+1+1+1+1+1=11` assignment
changes.

- [ ] **Step 5: Run the identical nine-module GREEN, Task12P focused/security gates and inventory replay**

Run a fresh GREEN command without the RED wrapper or `red_exit` assertion:

```bash
set -e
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
  >.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/restoration-green.log 2>&1
sha256sum .superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/restoration-green.log
```

Then run:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_authority_deployment_cli \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  tools.ghb_phase1b.tests.test_task12_initial_release \
  tools.ghb_phase1b.tests.test_authorization \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_egress_guard
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations
```

Expected: the nine-module command exits `0` with `267` tests; every focused/security module is GREEN; all Task12P
symbols/tests remain present; e3/e4 execution remains locked; all real external-effect counters are `0`. Rerun Step 1's
inventory command and require the identical count/hash. Record GREEN raw-output SHA-256 and the exact-19 binary-diff
SHA-256 in `restoration-report.md`.

- [ ] **Step 6: Capture and review the restoration phase sentinel**

Run the unfiltered command once and retain its raw bytes:

```bash
set -euo pipefail
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
set +e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' \
  >"$report_dir/restoration-full-sentinel.log" 2>&1
full_exit=$?
set -e
printf 'restoration sentinel exit=%s\n' "$full_exit"
sha256sum "$report_dir/restoration-full-sentinel.log"
TASK_PHASE_LOG="$report_dir/restoration-full-sentinel.log" \
TASK_PHASE_EXIT="$full_exit" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import os
import re
from pathlib import Path

payload = Path(os.environ["TASK_PHASE_LOG"]).read_text(encoding="utf-8")
assert int(os.environ["TASK_PHASE_EXIT"]) != 0
ran = re.findall(r"^Ran .+$", payload, re.MULTILINE)
assert len(ran) == 1 and re.fullmatch(r"Ran 871 tests in [0-9.]+s", ran[0])
summary = re.findall(r"^(?:OK|FAILED)(?: .*)?$", payload, re.MULTILINE)
assert len(summary) == 1 and "skipped=2" in summary[0]
headers = re.findall(r"^(?:FAIL|ERROR): .+ \(([^)]+)\)$", payload, re.MULTILINE)
assert headers
assert all(
    value.startswith("test_task9_freeze.Task9FreezeTests.")
    or value.startswith(
        "tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests."
    )
    for value in headers
), headers
print("restoration phase-sentinel envelope PASS")
PY
```

Expected: exact `871` and `skipped=2`; every nonzero header is an old Task9-freeze binding check; paired modules and
Task12P focused/security checks are GREEN; no import/syntax/external error exists. Normalize only duration and temporary
absolute path text for fingerprints, retain the raw log, and obtain one fresh sentinel review `0/0/0`. The reviewer
must inspect the actual raw tracebacks; the parser is not the review.

If the RED is invalid, production was edited early, inventory drifts, a third-class failure appears, or a protected
path changes, stop. Preserve the ignored evidence, use `apply_patch` with the exact inverse of the saved test/source
patch to return to the clean reviewed scope base, prove a zero diff, and restart Step 2. Never use `git reset --hard`,
whole historical blobs or a synthetic tree.

- [ ] **Step 7: Update root3, prove exact19, commit and obtain the restoration review**

Use `apply_patch` to record restoration complete/review-pending and keep Task8.8/Task9/external blocked. Then run:

```bash
set -euo pipefail
git diff --check
git diff --name-only "$TASK9_RESTORATION_SCOPE_BASE_COMMIT" -- | sort \
  > /tmp/restoration.actual
printf '%s\n' \
  findings.md progress.md task_plan.md \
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
  tools/ghb_phase1b/tests/test_transport_canary.py | sort > /tmp/restoration.expected
diff -u /tmp/restoration.expected /tmp/restoration.actual
test "$(wc -l < /tmp/restoration.actual)" -eq 19
git diff --exit-code "$TASK9_RESTORATION_SCOPE_BASE_COMMIT" -- \
  tools/ghb_phase1b/adapter.py \
  tools/ghb_phase1b/authority_deployment.py \
  tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/completion_authority_service.py \
  tools/ghb_phase1b/execution_ledger.py \
  tools/ghb_phase1b/external_execution_lock.py \
  tools/ghb_phase1b/generation_termination.py \
  docs/superpowers/evidence docs/superpowers/scripts docs/evidence \
  starter-pack experiments/generic-harness-benchmark
wc -c task_plan.md findings.md progress.md
git add -- $(cat /tmp/restoration.expected)
git diff --cached --check
git commit -m "fix(stage-d): restore pre-switch e3 selectors"
test "$(git rev-parse HEAD^)" = "$TASK9_RESTORATION_SCOPE_BASE_COMMIT"
test "$(git show -s --format=%s HEAD)" = \
  "fix(stage-d): restore pre-switch e3 selectors"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

Expected: exact19, sole parent and subject; each root file is `<36000` bytes; protected zero and tracked clean. Record
commit/tree and hashes only in the ignored report/root authority. One fresh Spec/Quality review including the actual
sentinel must return `0/0/0` before Task 2. That reviewed identity becomes
`TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE`.

---

### Task 2: Create and review one docs-only Task8.8 direct-parent scope base

**Files:**

- Modify exact: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `task8-8-scope-base-report.md`
- Forbidden: every `tools/ghb_phase1b/**` path, all evidence/artifacts, starter-pack and benchmark

**Interfaces:**

- Consumes: reviewed `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE`.
- Produces: reviewed `TASK8_8_SCOPE_BASE_COMMIT/TREE`, the exact direct parent of Task8.8.
- Does not replace: the restoration identity used as Task8.8 raw-object evidence.

- [ ] **Step 1: Verify the reviewed restoration and write only the scope transition in root3**

Run `require_commit_tree`, require clean `HEAD == TASK8_8_RESTORATION_REVIEWED_COMMIT`, and verify the review target
equals that commit. Use `apply_patch` to set Task8.8 scope-base review-pending while Task8.8 implementation, Task9 and
all external actions remain blocked.

Expected: exact three changed paths and no runtime/artifact byte change.

- [ ] **Step 2: Commit the exact-three nonempty docs successor**

```bash
set -euo pipefail
git diff --name-only | sort > /tmp/task8-8-scope.actual
printf '%s\n' findings.md progress.md task_plan.md | sort \
  > /tmp/task8-8-scope.expected
diff -u /tmp/task8-8-scope.expected /tmp/task8-8-scope.actual
git diff --exit-code "$TASK8_8_RESTORATION_REVIEWED_COMMIT" -- \
  tools/ghb_phase1b docs/superpowers/evidence docs/superpowers/scripts \
  docs/evidence starter-pack experiments/generic-harness-benchmark
git diff --check
git add -- findings.md progress.md task_plan.md
git commit -m "docs(stage-d): authorize restored protocol refreeze"
test "$(git rev-parse HEAD^)" = "$TASK8_8_RESTORATION_REVIEWED_COMMIT"
test "$(git show -s --format=%s HEAD)" = \
  "docs(stage-d): authorize restored protocol refreeze"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

Expected: one nonempty single-parent exact-three docs commit; runtime, old artifacts, starter-pack and benchmark are
byte-identical to the reviewed restoration.

- [ ] **Step 3: Run one combined docs/scope review**

Run strict traceability, review-authorization, reviewer-assessment, active-task-migration and root-state self-check;
require root bytes `<36000` and `17/17/17`. One fresh no-context Spec/Plan/Quality review must return `0/0/0`.

Expected: reviewed commit/tree become `TASK8_8_SCOPE_BASE_COMMIT/TREE`. A failed review leaves Task8.8 blocked and
uses only another reviewed exact-three docs fix; it never permits a runtime or artifact edit.

---

### Task 3: Harden each-of-four selector drift and refreeze Task8.8 from the restoration tree

**Files:**

- Modify: `tools/ghb_phase1b/frozen_inputs.py`
- Modify: `tools/ghb_phase1b/tests/test_frozen_inputs.py`
- Modify: `tools/ghb_phase1b/tests/test_task9_freeze.py`
- Modify: `docs/evidence/stage_d_e4_clean_source_verifier.py`
- Modify: `docs/evidence/test_stage_d_e4_clean_source_verifier.py`
- Modify: `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `task8-8-red.log`, `task8-8-green.log`,
  `task8-8-full-sentinel.log`, `task8-8-report.md`

**Interfaces:**

- Consumes: evidence source `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE` and clean direct parent
  `TASK8_8_SCOPE_BASE_COMMIT/TREE`.
- Strengthens:
  `stage_d_protocol_selector_change_record(source_root: Path, before_tree_oid: str, after_tree_oid: str) -> list[dict[str, object]]`
  and the independent Task9/Task10 implementations so every exact selector has
  `(before_size,before_sha256) != (after_size,after_sha256)`.
- Produces: reviewed `TASK8_8_REVIEWED_COMMIT/TREE` after
  `fix(stage-d): harden restored protocol refreeze`.

**Fix round 1 amendment gate:** candidate `618b8c5b334c8691ace912bd26bda08554ee94e3` is rejected history only. It
proved size/SHA-256 relation checks and the independent Task9/Task10 paths, but did not prove that the production
constructor independently rereads and directly compares raw Git blob payloads. This amended Task3 must start from a
fresh-reviewed docs-only scope base and replay the complete TDD cycle below. Old candidate code, artifacts, patches,
reports and raw logs are evidence/history only: they are not seeds and cannot substitute for any RED, artifact rebuild,
GREEN, inventory, security or sentinel gate. Any missing adversarial raw-payload RED, exact-nine drift, third sentinel
header or scoped H1 rereview finding blocks Task9.

- [ ] **Step 1: Verify the two distinct bases and write the hardening RED in existing methods**

Require both identity pairs, clean `HEAD == TASK8_8_SCOPE_BASE_COMMIT`, exact parent chain, and zero diff from the
reviewed restoration for `tools/ghb_phase1b`, old Task8.8/Task9 artifacts, starter-pack and benchmark.

Without adding or renaming a test method, extend
`test_selector_record_requires_seven_immutable_owners_and_exact_four_changes` with four one-unchanged-selector cases:

```python
real_closure_record = frozen_inputs.stage_d_protocol_closure_record_at_tree
for unchanged in _SELECTOR_PATHS:
    unchanged_root = Path(raw) / ("unchanged-" + Path(unchanged).stem)
    _, unchanged_before = _protocol_repository(unchanged_root)
    for index, relative in enumerate(_SELECTOR_PATHS):
        if relative == unchanged:
            continue
        (unchanged_root / relative).write_bytes(
            f"selector-after-{index}\n".encode("utf-8")
        )
    _git(
        unchanged_root,
        "add",
        *[path for path in _SELECTOR_PATHS if path != unchanged],
    )
    _git(unchanged_root, "commit", "-qm", "three selector changes")
    unchanged_after = _git(
        unchanged_root, "rev-parse", "HEAD^{tree}"
    ).stdout.strip()
    def forge_changed_summary(
        source_root: Path,
        tree_oid: str,
        *,
        after_tree: str = unchanged_after,
        unchanged_path: str = unchanged,
    ) -> dict[str, object]:
        value = real_closure_record(source_root, tree_oid)
        if tree_oid == after_tree:
            value = copy.deepcopy(value)
            entry = next(
                item for item in value["files"]
                if item["path"] == unchanged_path
            )
            entry["sha256"] = (
                "sha256:" + "f" * 64
                if entry["sha256"] != "sha256:" + "f" * 64
                else "sha256:" + "e" * 64
            )
        return value

    with self.subTest(unchanged=unchanged), mock.patch.object(
        frozen_inputs,
        "stage_d_protocol_closure_record_at_tree",
        side_effect=forge_changed_summary,
    ), self.assertRaisesRegex(FrozenInputError, "did not change"):
        selector_record(unchanged_root, unchanged_before, unchanged_after)
```

The four cases retain actual raw equality for the named selector while forging its after-closure SHA-256 to a
different valid lowercase digest. Therefore the current derived-record comparison accepts the input and the RED proves
that the constructor itself must reread the raw Git blobs. In the same existing method, independently hide one real
immutable raw drift from the derived closure records and still require `immutable`:

```python
hidden_root = Path(raw) / "hidden-immutable-drift"
_, hidden_before = _protocol_repository(hidden_root)
for index, relative in enumerate(_SELECTOR_PATHS):
    (hidden_root / relative).write_bytes(
        f"selector-after-{index}\n".encode("utf-8")
    )
hidden_immutable = _IMMUTABLE_PATHS[0]
(hidden_root / hidden_immutable).write_bytes(b"hidden-immutable-drift\n")
_git(hidden_root, "add", *_SELECTOR_PATHS, hidden_immutable)
_git(hidden_root, "commit", "-qm", "hidden immutable drift")
hidden_after = _git(
    hidden_root, "rev-parse", "HEAD^{tree}"
).stdout.strip()
hidden_before_record = real_closure_record(hidden_root, hidden_before)
hidden_before_files = {
    item["path"]: item for item in hidden_before_record["files"]
}

def hide_immutable_summary(
    source_root: Path, tree_oid: str
) -> dict[str, object]:
    value = real_closure_record(source_root, tree_oid)
    if tree_oid == hidden_after:
        value = copy.deepcopy(value)
        index = next(
            position for position, item in enumerate(value["files"])
            if item["path"] == hidden_immutable
        )
        value["files"][index] = copy.deepcopy(
            hidden_before_files[hidden_immutable]
        )
    return value

with mock.patch.object(
    frozen_inputs,
    "stage_d_protocol_closure_record_at_tree",
    side_effect=hide_immutable_summary,
), self.assertRaisesRegex(FrozenInputError, "immutable"):
    selector_record(hidden_root, hidden_before, hidden_after)
```

In the same existing module, add an unchanged before/after tuple mutation to
`test_selector_digest_rejects_shape_order_and_value_drift`. In the existing
`Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift`, add four attributable source
mutations before the current schema/order/header cases:

```python
for index, path in enumerate(SELECTOR_PATHS):
    unchanged = copy.deepcopy(source)
    entry = unchanged["task9_selector_change_record"][index]
    entry["after_size"] = entry["before_size"]
    entry["after_sha256"] = entry["before_sha256"]
    unchanged["task9_selector_change_digest"] = _digest(
        unchanged["task9_selector_change_record"]
    )
    with self.subTest(unchanged=path), self.assertRaisesRegex(
        AssertionError, "selector did not change"
    ):
        self._assert_source(unchanged)
```

This is the independent Task9 RED: the current `_assert_source` reaches a stale historical binding mismatch with a
different message, so all four `assertRaisesRegex` controls fail for the intended reason. In Step 2, put this exact
relation check at the beginning of `_assert_source`, before commit/tree, historical Git or tracked-artifact equality:

```python
selector_record = source.get("task9_selector_change_record")
self.assertIs(type(selector_record), list)
self.assertEqual(len(selector_record), len(SELECTOR_PATHS))
for index, entry in enumerate(selector_record):
    self.assertIs(type(entry), dict)
    path = SELECTOR_PATHS[index]
    self.assertEqual(entry.get("path"), path)
    self.assertNotEqual(
        (entry.get("before_size"), entry.get("before_sha256")),
        (entry.get("after_size"), entry.get("after_sha256")),
        f"selector did not change: {path}",
    )
```

In `test_raw_git_recompute_matches_exact_task9_freeze`, patch the independent verifier's `_tree_blob` for one selector
so baseline and post trees return the same raw payload, then require `VerificationError` with `did not change`. Repeat
the subtest for each of the four literal selector paths. Preserve the historical positive recompute in that method.

Run:

```bash
set +e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs \
  tools.ghb_phase1b.tests.test_task9_freeze \
  docs.evidence.test_stage_d_e4_clean_source_verifier \
  >.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task8-8-red.log 2>&1
red_exit=$?
set -e
test "$red_exit" -ne 0
sha256sum .superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task8-8-red.log
```

Expected: nonzero behavior failures because the three implementations currently accept at least one unchanged
selector. Import, fixture and old-artifact sentinel failures do not count as the hardening RED.

- [ ] **Step 2: Implement the same each-of-four invariant three independent ways**

Use `apply_patch`. In `frozen_inputs.py` add both construction-time and record-validation checks:

```python
if (
    sizes["before_size"],
    digests["before_sha256"],
) == (
    sizes["after_size"],
    digests["after_sha256"],
):
    raise FrozenInputError("Stage-D protocol selector did not change")
```

In `stage_d_protocol_selector_change_record`, resolve both supplied identities first, independently reread every
literal owner through `_protocol_blob_at_tree`, and directly compare raw bytes before building or trusting either
closure summary:

```python
before_tree = _protocol_tree_oid(source_root, before_tree_oid)
after_tree = _protocol_tree_oid(source_root, after_tree_oid)
before_payloads = {
    relative: _protocol_blob_at_tree(source_root, before_tree, relative)
    for relative in _STAGE_D_PROTOCOL_OWNER_PATHS
}
after_payloads = {
    relative: _protocol_blob_at_tree(source_root, after_tree, relative)
    for relative in _STAGE_D_PROTOCOL_OWNER_PATHS
}
for relative in _STAGE_D_PROTOCOL_IMMUTABLE_PATHS:
    if before_payloads[relative] != after_payloads[relative]:
        raise FrozenInputError(
            f"Stage-D protocol immutable owner drifted: {relative}"
        )
for relative in _STAGE_D_PROTOCOL_SELECTOR_PATHS:
    if before_payloads[relative] == after_payloads[relative]:
        raise FrozenInputError(
            f"Stage-D protocol selector did not change: {relative}"
        )
before = stage_d_protocol_closure_record_at_tree(source_root, before_tree)
after = stage_d_protocol_closure_record_at_tree(source_root, after_tree)
```

Only after these eleven raw comparisons may the helper emit the existing four size/SHA-256 entries. Keep the
independent `_validate_protocol_selector_record` pair inequality above; raw equality checks supplement and never
replace the canonical `(size,sha256)` relation gate.

In the independent Task10 verifier's `_selector_record` compare raw `before` and `after` bytes and raise
`VerificationError(f"selector did not change: {path}")` on equality. Its `_validate_selector_record` independently
rejects equality of the two size/digest pairs. Do not import or call `frozen_inputs` from this verifier.

Parameterize the Task10 verifier now so future identities are required arguments, not historical defaults. Change the
receipt signature line to:

```python
def emit_test_receipt(
    repo: Path, *, freeze_commit: str
) -> bytes:
```

Retain its existing body. Remove the historical defaults from `validate_binding` and `recompute_freeze`; every caller,
including historical tests, passes the expected identities explicitly. Their signatures become:

```python
def validate_binding(
    value: object,
    *,
    expected_freeze_commit: str,
    expected_freeze_tree: str,
) -> dict[str, object]:

def recompute_freeze(
    repo: Path,
    *,
    freeze_commit: str,
    freeze_tree: str,
    scope_base_commit: str,
    scope_base_tree: str,
    reviewed_baseline_commit: str,
    reviewed_baseline_tree: str,
) -> dict[str, object]:
```

Keep their displayed existing bodies with these now-required parameters. Replace `replay_test_receipt` with:

```python
def replay_test_receipt(
    repo: Path, payload: bytes, *, freeze_commit: str
) -> dict[str, object]:
    repo = Path(repo).resolve()
    _require_oid(freeze_commit, "receipt freeze commit")
    receipt = validate_test_receipt_bytes(payload)
    head = _git(repo, "rev-parse", "HEAD").decode().strip()
    if head != freeze_commit:
        raise VerificationError("receipt checkout is not the expected freeze commit")
    if receipt["implementation_head"] != freeze_commit:
        raise VerificationError("Test Receipt does not bind the expected freeze commit")
    tree, _ = _parse_commit(repo, freeze_commit)
    if receipt["source_digest"] != _stage_d_source_digest(repo, tree):
        raise VerificationError("Test Receipt source digest drifted")
    if receipt["runner_path"] != str(Path(sys.executable).resolve()):
        raise VerificationError("Test Receipt runner path drifted")
    if receipt["runner_digest"] != _runner_digest():
        raise VerificationError("Test Receipt runner digest drifted")
    if receipt["test_tree_digest"] != _test_tree_digest(repo, tree):
        raise VerificationError("Test Receipt test tree drifted")
    if receipt["environment_digest"] != _environment_digest():
        raise VerificationError("Test Receipt environment drifted")
    process, test_count, reasons = _run_frozen_tests(repo)
    if process.returncode != 0:
        raise VerificationError("replayed full Stage-D discovery failed")
    if receipt["test_count"] != test_count:
        raise VerificationError("replayed Test Receipt count drifted")
    if receipt["executed_count"] != test_count - len(reasons):
        raise VerificationError("replayed Test Receipt executed count drifted")
    if receipt["skip_count"] != len(reasons) or receipt["skip_reasons"] != reasons:
        raise VerificationError("replayed Test Receipt skip evidence drifted")
    if receipt["stdout_digest"] != _stable_stream_digest(process.stdout):
        raise VerificationError("replayed Test Receipt stdout drifted")
    if receipt["stderr_digest"] != _stable_stream_digest(process.stderr):
        raise VerificationError("replayed Test Receipt stderr drifted")
    return receipt
```

Replace `build_source_manifest` with this explicit repo/identity form; it passes both expected freeze identities to
`validate_binding` and independently binds the receipt to the supplied commit/tree source:

```python
def build_source_manifest(
    repo: Path,
    *,
    binding_bytes: bytes,
    receipt_bytes: bytes,
    clean_checkout: Mapping[str, object],
    expected_freeze_commit: str,
    expected_freeze_tree: str,
) -> bytes:
    repo = Path(repo).resolve()
    binding = validate_binding(
        json.loads(binding_bytes),
        expected_freeze_commit=expected_freeze_commit,
        expected_freeze_tree=expected_freeze_tree,
    )
    if canonical_json_bytes(binding) != binding_bytes:
        raise VerificationError("Task10 binding bytes are not canonical")
    receipt = validate_test_receipt_bytes(receipt_bytes)
    if receipt["implementation_head"] != expected_freeze_commit:
        raise VerificationError("Test Receipt implementation head drifted")
    expected_source_digest = _stage_d_source_digest(repo, expected_freeze_tree)
    if receipt["source_digest"] != expected_source_digest:
        raise VerificationError("Test Receipt source digest differs from freeze tree")
    body: dict[str, object] = {
        "record_type": "stage_d_e4_clean_source_evidence_v1",
        "schema_version": 1,
        "freeze_commit_oid": binding["freeze_commit_oid"],
        "freeze_tree_oid": binding["freeze_tree_oid"],
        "clean_checkout": dict(clean_checkout),
        "binding_digest": _sha256(binding_bytes),
        "source_digest": expected_source_digest,
        "test_receipt_digest": receipt["digest"],
        "test_count": receipt["test_count"],
        "executed_count": receipt["executed_count"],
        "skip_count": receipt["skip_count"],
        "procedure_boundary": {
            "local_clone_only": True,
            "network_actions": 0,
            "push_actions": 0,
            "authority_actions": 0,
            "provider_calls": 0,
            "model_calls": 0,
            "canary_runs": 0,
            "screen_runs": 0,
        },
    }
    body["digest"] = _sha256(canonical_json_bytes(body))
    payload = canonical_json_bytes(body)
    validate_source_manifest_bytes(payload)
    return payload
```

Replace `verify_evidence_package` with:

```python
def verify_evidence_package(
    repo: Path,
    *,
    freeze_commit: str,
    freeze_tree: str,
    scope_base_commit: str,
    scope_base_tree: str,
    reviewed_baseline_commit: str,
    reviewed_baseline_tree: str,
    binding_path: Path,
    manifest_path: Path,
    receipt_path: Path,
    replay_receipt: bool,
) -> dict[str, bool]:
    repo = Path(repo).resolve()
    recomputed = recompute_freeze(
        repo,
        freeze_commit=freeze_commit,
        freeze_tree=freeze_tree,
        scope_base_commit=scope_base_commit,
        scope_base_tree=scope_base_tree,
        reviewed_baseline_commit=reviewed_baseline_commit,
        reviewed_baseline_tree=reviewed_baseline_tree,
    )
    binding_bytes = Path(binding_path).read_bytes()
    try:
        binding_value = json.loads(binding_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError("Task10 binding is not JSON") from error
    binding = validate_binding(
        binding_value,
        expected_freeze_commit=freeze_commit,
        expected_freeze_tree=freeze_tree,
    )
    if canonical_json_bytes(binding) != binding_bytes:
        raise VerificationError("Task10 binding bytes are not canonical")
    if binding != recomputed["binding"]:
        raise VerificationError("Task10 binding differs from raw Git recomputation")

    receipt_bytes = Path(receipt_path).read_bytes()
    receipt = validate_test_receipt_bytes(receipt_bytes)
    if replay_receipt:
        receipt = replay_test_receipt(
            repo, receipt_bytes, freeze_commit=freeze_commit
        )
    if receipt["implementation_head"] != freeze_commit:
        raise VerificationError("Test Receipt implementation head drifted")
    source_digest = _stage_d_source_digest(repo, freeze_tree)
    if receipt["source_digest"] != source_digest:
        raise VerificationError("Test Receipt source digest differs from freeze tree")

    manifest = validate_source_manifest_bytes(Path(manifest_path).read_bytes())
    expected_manifest_fields = {
        "freeze_commit_oid": binding["freeze_commit_oid"],
        "freeze_tree_oid": binding["freeze_tree_oid"],
        "binding_digest": _sha256(binding_bytes),
        "source_digest": source_digest,
        "test_receipt_digest": receipt["digest"],
        "test_count": receipt["test_count"],
        "executed_count": receipt["executed_count"],
        "skip_count": receipt["skip_count"],
    }
    for field, expected in expected_manifest_fields.items():
        if manifest[field] != expected:
            raise VerificationError(
                f"source manifest {field} cross-binding drifted"
            )
    return {
        "binding_verified": True,
        "source_manifest_verified": True,
        "test_receipt_verified": True,
    }
```

Replace `_generate` so every helper receives the required CLI identities:

```python
def _generate(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    clean = clean_checkout_observations(repo, args.freeze_commit)
    result = recompute_freeze(
        repo,
        freeze_commit=args.freeze_commit,
        freeze_tree=args.freeze_tree,
        scope_base_commit=args.scope_base_commit,
        scope_base_tree=args.scope_base_tree,
        reviewed_baseline_commit=args.baseline_commit,
        reviewed_baseline_tree=args.baseline_tree,
    )
    binding_bytes = canonical_json_bytes(result["binding"])
    receipt_bytes = emit_test_receipt(
        repo, freeze_commit=args.freeze_commit
    )
    manifest_bytes = build_source_manifest(
        repo,
        binding_bytes=binding_bytes,
        receipt_bytes=receipt_bytes,
        clean_checkout=clean,
        expected_freeze_commit=args.freeze_commit,
        expected_freeze_tree=args.freeze_tree,
    )
    _write_output(args.binding_out, binding_bytes)
    _write_output(args.receipt_out, receipt_bytes)
    _write_output(args.manifest_out, manifest_bytes)
    summary = {
        "binding_digest": _sha256(binding_bytes),
        "manifest_digest": json.loads(manifest_bytes)["digest"],
        "receipt_digest": json.loads(receipt_bytes)["digest"],
        "test_count": json.loads(receipt_bytes)["test_count"],
        "executed_count": json.loads(receipt_bytes)["executed_count"],
        "skip_count": json.loads(receipt_bytes)["skip_count"],
    }
    print(canonical_json_bytes(summary).decode("utf-8"))
    return 0
```

The parser's six identity options have no defaults:

```python
generate.add_argument("--freeze-commit", required=True)
generate.add_argument("--freeze-tree", required=True)
generate.add_argument("--scope-base-commit", required=True)
generate.add_argument("--scope-base-tree", required=True)
generate.add_argument("--baseline-commit", required=True)
generate.add_argument("--baseline-tree", required=True)
```

Extend the existing verifier tests without adding or renaming an FQN. In
`test_raw_git_recompute_matches_exact_task9_freeze`, use explicit identities under poisoned module constants, then
reject each of the six supplied identities independently:

```python
identity_args = {
    "freeze_commit": FREEZE,
    "freeze_tree": FREEZE_TREE,
    "scope_base_commit": SCOPE_BASE,
    "scope_base_tree": SCOPE_BASE_TREE,
    "reviewed_baseline_commit": BASELINE,
    "reviewed_baseline_tree": BASELINE_TREE,
}
with mock.patch.multiple(
    verifier,
    TASK9_FREEZE_COMMIT="f" * 40,
    TASK9_FREEZE_TREE="e" * 40,
    TASK9_SCOPE_BASE_COMMIT="d" * 40,
    TASK9_SCOPE_BASE_TREE="c" * 40,
    TASK8_8_BASELINE_COMMIT="b" * 40,
    TASK8_8_BASELINE_TREE="a" * 40,
):
    explicit = verifier.recompute_freeze(ROOT, **identity_args)
self.assertEqual(explicit["binding"]["freeze_commit_oid"], FREEZE)
for name in identity_args:
    drifted = dict(identity_args)
    drifted[name] = "0" * 40
    with self.subTest(identity=name), self.assertRaises(
        verifier.VerificationError
    ):
        verifier.recompute_freeze(ROOT, **drifted)
```

Add `from unittest import mock`. In `test_manifest_and_receipt_byte_mutations_are_rejected`, prove replay uses its
explicit commit for both checkout and receipt rather than the poisoned historical constant:

```python
receipt_path = ROOT / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json"
receipt_bytes = receipt_path.read_bytes()
receipt = json.loads(receipt_bytes)
process = subprocess.CompletedProcess(
    args=list(verifier.TEST_COMMAND), returncode=0,
    stdout=b"replayed stdout", stderr=b"replayed stderr",
)
with mock.patch.object(verifier, "TASK9_FREEZE_COMMIT", "f" * 40), \
     mock.patch.object(verifier, "_git", return_value=(FREEZE + "\n").encode()), \
     mock.patch.object(verifier, "_parse_commit", return_value=(FREEZE_TREE, (SCOPE_BASE,))), \
     mock.patch.object(verifier, "_stage_d_source_digest", return_value=receipt["source_digest"]), \
     mock.patch.object(verifier, "_runner_digest", return_value=receipt["runner_digest"]), \
     mock.patch.object(verifier, "_test_tree_digest", return_value=receipt["test_tree_digest"]), \
     mock.patch.object(verifier, "_environment_digest", return_value=receipt["environment_digest"]), \
     mock.patch.object(
         verifier, "_run_frozen_tests",
         return_value=(process, receipt["test_count"], receipt["skip_reasons"]),
     ), \
     mock.patch.object(
         verifier, "_stable_stream_digest",
         side_effect=(receipt["stdout_digest"], receipt["stderr_digest"]),
     ):
    replayed = verifier.replay_test_receipt(
        ROOT, receipt_bytes, freeze_commit=FREEZE
    )
self.assertEqual(replayed["implementation_head"], FREEZE)
with self.assertRaises(verifier.VerificationError):
    verifier.replay_test_receipt(
        ROOT, receipt_bytes, freeze_commit="0" * 40
    )
wrong_receipt = dict(receipt)
wrong_receipt["implementation_head"] = "1" * 40
wrong_receipt["digest"] = verifier.digest_without_self(wrong_receipt)
with mock.patch.object(verifier, "_git", return_value=(FREEZE + "\n").encode()):
    with self.assertRaises(verifier.VerificationError):
        verifier.replay_test_receipt(
            ROOT,
            verifier.canonical_json_bytes(wrong_receipt),
            freeze_commit=FREEZE,
        )
```

Add `import subprocess` for that existing test. In `test_binding_rejects_wrong_freeze_and_own_identity`, make both
expected binding identities explicit in the positive and negative calls:

```python
verifier.validate_binding(
    binding,
    expected_freeze_commit=FREEZE,
    expected_freeze_tree=FREEZE_TREE,
)
wrong = dict(binding)
wrong["freeze_tree_oid"] = "0" * 40
with self.assertRaises(verifier.VerificationError):
    verifier.validate_binding(
        wrong,
        expected_freeze_commit=FREEZE,
        expected_freeze_tree=FREEZE_TREE,
    )
```

Finally, in `test_current_evidence_package_is_cross_bound`, load the
three tracked payloads and call both manifest construction and package verification under the same six poisoned
module constants, while passing all historical identities explicitly:

```python
binding_path = ROOT / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json"
manifest_path = ROOT / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json"
receipt_path = ROOT / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json"
poison = {
    "TASK9_FREEZE_COMMIT": "f" * 40,
    "TASK9_FREEZE_TREE": "e" * 40,
    "TASK9_SCOPE_BASE_COMMIT": "d" * 40,
    "TASK9_SCOPE_BASE_TREE": "c" * 40,
    "TASK8_8_BASELINE_COMMIT": "b" * 40,
    "TASK8_8_BASELINE_TREE": "a" * 40,
}
clean = {
    "detached_head": True,
    "git_status_clean": True,
    "local_branch_count": 0,
    "remote_count": 0,
}
with mock.patch.multiple(verifier, **poison):
    rebuilt_manifest = verifier.build_source_manifest(
        ROOT,
        binding_bytes=binding_path.read_bytes(),
        receipt_bytes=receipt_path.read_bytes(),
        clean_checkout=clean,
        expected_freeze_commit=FREEZE,
        expected_freeze_tree=FREEZE_TREE,
    )
    result = verifier.verify_evidence_package(
        ROOT,
        freeze_commit=FREEZE,
        freeze_tree=FREEZE_TREE,
        scope_base_commit=SCOPE_BASE,
        scope_base_tree=SCOPE_BASE_TREE,
        reviewed_baseline_commit=BASELINE,
        reviewed_baseline_tree=BASELINE_TREE,
        binding_path=binding_path,
        manifest_path=manifest_path,
        receipt_path=receipt_path,
        replay_receipt=False,
    )
self.assertEqual(
    json.loads(rebuilt_manifest)["freeze_commit_oid"], FREEZE
)
self.assertEqual(result, {
    "binding_verified": True,
    "source_manifest_verified": True,
    "test_receipt_verified": True,
})
```

Historical tests pass all historical identities explicitly; no future admission path reads a module-level historical
OID. Task 6's CLI and Python commands already supply all six future identity arguments.

Expected: production helper, Task9 independent test and Task10 independent verifier agree on results but do not share
an implementation or emitted record object.

- [ ] **Step 3: Rebuild the six-field Task8.8 artifact from the reviewed restoration tree**

The artifact has exact keys
`immutable_owner_paths,protocol_closure_digest,protocol_closure_record,record_type,schema_version,selector_owner_paths`,
type `stage_d_e4_downstream_protocol_baseline_v1` and version `1`. Its raw 11-owner blobs come only from
`TASK8_8_RESTORATION_REVIEWED_TREE` and it contains no commit/tree/OID.

Generate canonical bytes to a fresh ignored file, independently recompute them with the Task10 verifier's raw-Git
implementation, and compare:

```bash
set -euo pipefail
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
TASK8_8_RESTORATION_REVIEWED_TREE="$TASK8_8_RESTORATION_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY' \
  >"$report_dir/task8-8-candidate.json"
import json
import os
from pathlib import Path
from tools.ghb_phase1b.frozen_inputs import stage_d_protocol_baseline_artifact_at_tree
value = stage_d_protocol_baseline_artifact_at_tree(
    Path.cwd(), os.environ["TASK8_8_RESTORATION_REVIEWED_TREE"]
)
print(json.dumps(value, sort_keys=True, indent=2,
                 ensure_ascii=False, allow_nan=False))
PY
TASK8_8_RESTORATION_REVIEWED_TREE="$TASK8_8_RESTORATION_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY' \
  >"$report_dir/task8-8-independent.json"
import hashlib
import json
import os
from pathlib import Path
from docs.evidence.stage_d_e4_clean_source_verifier import _closure_record
owners = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
closure = _closure_record(Path.cwd(), os.environ["TASK8_8_RESTORATION_REVIEWED_TREE"])
closure_bytes = json.dumps(closure, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode()
value = {
    "record_type": "stage_d_e4_downstream_protocol_baseline_v1",
    "schema_version": 1,
    "protocol_closure_record": closure,
    "protocol_closure_digest": "sha256:" + hashlib.sha256(closure_bytes).hexdigest(),
    "immutable_owner_paths": list(owners[:6] + (owners[9],)),
    "selector_owner_paths": [owners[6], owners[7], owners[8], owners[10]],
}
print(json.dumps(value, sort_keys=True, indent=2,
                 ensure_ascii=False, allow_nan=False))
PY
cmp "$report_dir/task8-8-candidate.json" "$report_dir/task8-8-independent.json"
```

Both candidates must equal
`json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"`. Generate one multiline
custom patch without writing the tracked file, then persist only with `apply_patch`:

```bash
TASK8_8_CANDIDATE="$report_dir/task8-8-independent.json" \
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' >"$report_dir/task8-8-artifact.patch"
import os
import json
from pathlib import Path
target = Path("docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json")
old = target.read_text(encoding="utf-8")
new = Path(os.environ["TASK8_8_CANDIDATE"]).read_text(encoding="utf-8")
assert old.endswith("\n") and not old.endswith("\n\n")
assert new.endswith("\n") and not new.endswith("\n\n")
assert new == json.dumps(
    json.loads(new), sort_keys=True, indent=2,
    ensure_ascii=False, allow_nan=False,
) + "\n"
assert old != new
lines = ["*** Begin Patch", f"*** Update File: {target}", "@@"]
lines.extend("-" + line for line in old.splitlines())
lines.extend("+" + line for line in new.splitlines())
lines.append("*** End Patch")
print("\n".join(lines))
PY
apply_patch <"$report_dir/task8-8-artifact.patch"
cmp "$report_dir/task8-8-independent.json" \
  docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json
```

Expected: literal owner order; immutable projection exact seven; baseline selector projection exact
`authorization,live_boundary,coordinator,transport_canary` owner order; no own identity.

- [ ] **Step 4: Run GREEN, exact-nine scope, inventory and the second phase sentinel**

Run a fresh plain GREEN command, without the Step 1 RED wrapper or `red_exit` assertion:

```bash
set -e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs \
  tools.ghb_phase1b.tests.test_task9_freeze \
  docs.evidence.test_stage_d_e4_clean_source_verifier \
  >.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task8-8-green.log 2>&1
sha256sum .superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task8-8-green.log
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs \
  docs.evidence.test_stage_d_e4_clean_source_verifier
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations
```

Rerun the exact 267 inventory. Capture unfiltered discovery using Task 1's sentinel procedure into
`task8-8-full-sentinel.log`. Expected: exact `871/skipped=2`; all new hardening and Task12P tests GREEN; every nonzero
header is still an old Task9 freeze binding check; the raw log and new normalized fingerprints differ from and do not
reuse the restoration sentinel.

Update root3 with `apply_patch` and run:

```bash
git diff --name-only "$TASK8_8_SCOPE_BASE_COMMIT" -- | sort > /tmp/task8-8.actual
printf '%s\n' \
  docs/evidence/stage_d_e4_clean_source_verifier.py \
  docs/evidence/test_stage_d_e4_clean_source_verifier.py \
  docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json \
  findings.md progress.md task_plan.md \
  tools/ghb_phase1b/frozen_inputs.py \
  tools/ghb_phase1b/tests/test_frozen_inputs.py \
  tools/ghb_phase1b/tests/test_task9_freeze.py | sort > /tmp/task8-8.expected
diff -u /tmp/task8-8.expected /tmp/task8-8.actual
git diff --exit-code "$TASK8_8_SCOPE_BASE_COMMIT" -- \
  tools/ghb_phase1b/generation_contract.py \
  tools/ghb_phase1b/auth_route.py \
  tools/ghb_phase1b/authorization.py \
  tools/ghb_phase1b/manifest.py \
  tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/authority_deployment.py \
  starter-pack experiments/generic-harness-benchmark
```

Expected: mandatory exact nine. The seven restored production assignments remain byte-identical to the reviewed
restoration; no stale Task9 artifact is changed.

- [ ] **Step 5: Commit, review and bind Task8.8**

```bash
git diff --check
git add -- $(cat /tmp/task8-8.expected)
git commit -m "fix(stage-d): harden restored protocol refreeze"
test "$(git rev-parse HEAD^)" = "$TASK8_8_SCOPE_BASE_COMMIT"
test "$(git show -s --format=%s HEAD)" = \
  "fix(stage-d): harden restored protocol refreeze"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

Expected: exact sole parent and exact-nine scope. Record the commit/tree only in ignored report/root authority. One
combined fresh Task8.8 source/sentinel review must return `0/0/0`; then and only then set
`TASK8_8_REVIEWED_COMMIT/TREE`. A selector unchanged, fifth selector drift, immutable drift, wrong raw source,
self-reference or sentinel drift blocks Task9 and requires a reviewed amendment/new scope base.

---

### Task 4: Create and review one docs-only Task9 direct-parent scope base

**Files:**

- Modify exact:
  `docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`,
  `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `task9-scope-base-report.md`
- Forbidden: runtime/tests, Task8.8 artifact, four Task9 artifacts, generator, Task10 verifier, starter-pack, benchmark

**Interfaces:**

- Consumes: reviewed `TASK8_8_REVIEWED_COMMIT/TREE`.
- Produces: reviewed `TASK9_SCOPE_BASE_COMMIT/TREE`, Task9's exact direct parent.

- [ ] **Step 1: Record the reviewed Task8.8 identity without changing executable bytes**

Require clean `HEAD == TASK8_8_REVIEWED_COMMIT`. Use `apply_patch` to update only the active Stage-D plan's current
identity/status paragraph and root3; do not change the executable Task9 contract established by this plan.

Expected: exact four docs paths; all `tools/ghb_phase1b`, Task8.8 artifact and 11 owner blobs are unchanged.

- [ ] **Step 2: Commit and mechanically audit the docs-only chain**

```bash
set -euo pipefail
git diff --name-only | sort > /tmp/task9-scope.actual
printf '%s\n' \
  docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md \
  findings.md progress.md task_plan.md | sort > /tmp/task9-scope.expected
diff -u /tmp/task9-scope.expected /tmp/task9-scope.actual
git diff --exit-code "$TASK8_8_REVIEWED_COMMIT" -- \
  tools/ghb_phase1b docs/superpowers/evidence docs/superpowers/scripts \
  docs/evidence starter-pack experiments/generic-harness-benchmark
git diff --check
git add -- $(cat /tmp/task9-scope.expected)
git commit -m "docs(stage-d): authorize rebuilt e4 source freeze"
test "$(git rev-parse HEAD^)" = "$TASK8_8_REVIEWED_COMMIT"
test "$(git show -s --format=%s HEAD)" = \
  "docs(stage-d): authorize rebuilt e4 source freeze"
```

Expected: one nonempty single-parent exact-four docs commit.

- [ ] **Step 3: Obtain the combined Task9 scope review**

Run root budgets, strict `17/17/17` and all workflow authorization/migration/self-check gates. One fresh no-context
Spec/Plan/Quality review must return `0/0/0`.

Expected: the reviewed commit/tree become `TASK9_SCOPE_BASE_COMMIT/TREE`. Until then, tests, generator, production and
artifacts remain blocked.

---

### Task 5: Perform the real staged e3→e4 switch and rebuild all four Task9 artifacts

**Files:**

- Modify production exact seven:
  `generation_contract.py`, `auth_route.py`, `authorization.py`, `manifest.py`,
  `live_boundary.py`, `coordinator.py`, `transport_canary.py` under `tools/ghb_phase1b/`
- Modify exact nine paired test modules from Task 1 plus
  `tools/ghb_phase1b/tests/test_task9_freeze.py`
- Modify: `docs/superpowers/scripts/stage_d_e4_task9_freeze.py`
- Replace exact four:
  `stage-d-e4-task9-source-freeze.json`,
  `stage-d-e4-task9-screen-schedule-freeze.json`,
  `stage-d-e4-task9-canary-ledger-header.json`,
  `stage-d-e4-task9-screen-ledger-header.json` under `docs/superpowers/evidence/`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `task9-red.log`, `task9-build/`, `task9-artifacts.patch`,
  `task9-green.log`, `task9-full.log`, `task9-report.md`

**Interfaces:**

- Consumes: reviewed baseline `TASK8_8_REVIEWED_COMMIT/TREE` and clean direct parent
  `TASK9_SCOPE_BASE_COMMIT/TREE`.
- Produces: reviewed `TASK9_FREEZE_COMMIT/TREE` with exact-eight source artifact, exact 40-slot schedule, exact Canary
  and Screen headers, `LIVE=e4` and Authority execution still locked.
- The generator signature becomes:
  `build_artifacts(*, source_root: Path, task8_8_commit: str, task8_8_tree: str, task9_scope_base_commit: str, task9_scope_base_tree: str) -> dict[str, dict[str, object]]`.

- [ ] **Step 1: Make tests/generator require the new identities, real changes and fresh-empty output, then capture RED**

Require both identities and clean `HEAD == TASK9_SCOPE_BASE_COMMIT`. Use `apply_patch` to replace only the nine
phase-specific test fragments with these exact e4 bodies/targets; keep all historical APIs/fixtures and the 267
inventory unchanged:

```python
# test_generation_contract.py
def test_e4_is_the_only_live_sol_high_generation(self) -> None:
    self.assertEqual(LIVE_SOL_HIGH_GENERATION, E4_SOL_HIGH_GENERATION)
    self.assertEqual(
        LIVE_SOL_HIGH_GENERATION,
        "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
    )
    self.assertEqual(
        validate_live_generation_name(LIVE_SOL_HIGH_GENERATION),
        LIVE_SOL_HIGH_GENERATION,
    )
    with self.assertRaises(ValueError):
        validate_live_generation_name(E3_SOL_HIGH_GENERATION)

# test_authorization_packet.py
def test_public_authorization_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import authorization
    self.assertIs(
        authorization.validate_authorization_packet,
        authorization.validate_e4_authorization_packet_v2,
    )

# test_manifest.py
def test_public_manifest_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import manifest as manifest_module
    self.assertIs(
        manifest_module.validate_manifest,
        manifest_module.validate_e4_manifest_v2,
    )

# test_live_boundary.py
def test_public_live_boundary_selector_is_exact_e4_v2(self) -> None:
    from tools.ghb_phase1b import live_boundary as boundary_module
    self.assertIs(
        boundary_module.validate_live_boundary,
        boundary_module.validate_e4_boundary_candidate_v2,
    )

# test_coordinator.py
def test_public_screen_selector_is_exact_e4_v3(self) -> None:
    from tools.ghb_phase1b import coordinator as coordinator_module
    self.assertIs(
        coordinator_module.run_screen,
        coordinator_module.run_e4_downstream_candidate_v3,
    )
```

In `AuthRouteTests.test_reopened_historical_apis_keep_exact_signatures_and_future_selector_split`, preserve its
signature matrix and in-memory historical simulation, but set its initial on-disk block to:

```python
self.assertEqual(
    (
        route_module.AUTH_ROUTE_RECORD_TYPE,
        route_module.AUTH_ROUTE_CONTRACT_ID,
        route_module.AUTH_ROUTE_EXPERIMENT_GENERATION,
    ),
    (
        route_module._DORMANT_E4_AUTH_ROUTE_RECORD_TYPE,
        route_module._DORMANT_E4_AUTH_ROUTE_CONTRACT_ID,
        route_module._DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION,
    ),
)
self.assertIs(
    route_module.build_auth_route_contract,
    route_module.build_e4_auth_route_contract_v2,
)
self.assertIs(
    route_module.validate_auth_route_contract,
    route_module.validate_e4_auth_route_contract_v2,
)
self.assertIs(
    authorization_module.validate_authorization_packet,
    authorization_module.validate_e4_authorization_packet_v2,
)
self.assertIs(
    manifest_module.validate_manifest,
    manifest_module.validate_e4_manifest_v2,
)
self.assertIs(
    boundary_module.validate_live_boundary,
    boundary_module.validate_e4_boundary_candidate_v2,
)
self.assertIs(
    coordinator_module.run_screen,
    coordinator_module.run_e4_downstream_candidate_v3,
)
self.assertIs(
    transport_module.run_transport_canary,
    transport_module.run_e4_transport_canary_v3,
)
```

Make the two egress methods and the security oracle require e4:

```python
# test_egress_integration.py
def test_e4_transport_runner_is_the_exact_live_selector(self) -> None:
    self.assertIs(
        transport_canary_module.run_transport_canary,
        transport_canary_module.run_e4_transport_canary_v3,
    )
    self.assertEqual(
        tuple(
            inspect.signature(
                transport_canary_module.run_e4_transport_canary_v3
            ).parameters
        ),
        (
            "adapter", "phase_permit", "authorization_packet",
            "validation_context", "verification_time_utc", "lock_root",
            "ledger_root", "evidence_root", "source_root",
        ),
    )

def test_live_integration_generation_is_exact_e4(self) -> None:
    from tools.ghb_phase1b.generation_contract import (
        E3_SOL_HIGH_GENERATION,
        E4_SOL_HIGH_GENERATION,
        LIVE_SOL_HIGH_GENERATION,
    )
    self.assertEqual(LIVE_SOL_HIGH_GENERATION, E4_SOL_HIGH_GENERATION)
    self.assertNotEqual(LIVE_SOL_HIGH_GENERATION, E3_SOL_HIGH_GENERATION)

# test_stage_d_security_regressions.py
def test_e4_permit_work_selects_live_generation_e4(self) -> None:
    from tools.ghb_phase1b import generation_contract
    self.assertEqual(
        generation_contract.LIVE_SOL_HIGH_GENERATION,
        generation_contract.E4_SOL_HIGH_GENERATION,
    )
    self.assertNotEqual(
        generation_contract.LIVE_SOL_HIGH_GENERATION,
        generation_contract.E3_SOL_HIGH_GENERATION,
    )
```

In `TransportCanaryTests.test_transport_runners_have_exact_generation_specific_interfaces`, replace only its two
alias assertions with:

```python
self.assertIs(current, e4)
self.assertIsNot(current, historical)
```

In `test_task9_freeze.py` replace the historical fixed identities with the reviewed Task8.8 pair, retain exact
lexicographic:

```python
SOURCE_FIELDS = (
    "task8_8_baseline_commit_oid",
    "task8_8_baseline_protocol_closure_digest",
    "task8_8_baseline_protocol_closure_record",
    "task8_8_baseline_tree_oid",
    "task9_post_switch_protocol_closure_digest",
    "task9_post_switch_protocol_closure_record",
    "task9_selector_change_digest",
    "task9_selector_change_record",
)
```

Add a module-level independent
`validate_artifact_directory(directory: Path, *, task8_8_commit: str, task8_8_tree: str) -> None` that uses the
existing raw `git`/canonical/schedule/header helpers, never imports/calls the generator, and validates the four named
files in the supplied directory. Add this implementation:

```python
def validate_artifact_directory(
    directory: Path, *, task8_8_commit: str, task8_8_tree: str
) -> None:
    directory = Path(directory).resolve(strict=True)
    names = (SOURCE_NAME, SCHEDULE_NAME, CANARY_NAME, SCREEN_NAME)
    entries = tuple(directory.iterdir())
    if {path.name for path in entries} != set(names):
        raise AssertionError("Task9 artifact directory is not exact four")
    if any(not path.is_file() or path.is_symlink() for path in entries):
        raise AssertionError("Task9 artifact is not a regular file")
    artifacts: dict[str, dict[str, object]] = {}
    for name in names:
        payload = (directory / name).read_bytes()
        value = json.loads(payload)
        if type(value) is not dict or payload != _canonical(value):
            raise AssertionError(f"noncanonical artifact: {name}")
        artifacts[name] = value

    if _git("rev-parse", f"{task8_8_commit}^{{tree}}") != task8_8_tree:
        raise AssertionError("Task8.8 commit/tree mismatch")
    source = artifacts[SOURCE_NAME]
    if tuple(source) != SOURCE_FIELDS:
        raise AssertionError("Task9 source fields drifted")
    baseline = _raw_closure(task8_8_tree)
    staged_tree = _git("write-tree")
    if not isinstance(staged_tree, str):
        raise AssertionError("Task9 staged tree is not text")
    post = _raw_closure(staged_tree)
    expected_source = {
        "task8_8_baseline_commit_oid": task8_8_commit,
        "task8_8_baseline_tree_oid": task8_8_tree,
        "task8_8_baseline_protocol_closure_record": baseline,
        "task8_8_baseline_protocol_closure_digest": _digest(baseline),
        "task9_post_switch_protocol_closure_record": post,
        "task9_post_switch_protocol_closure_digest": _digest(post),
    }
    before = {entry["path"]: entry for entry in baseline["files"]}
    after = {entry["path"]: entry for entry in post["files"]}
    for relative in IMMUTABLE_PATHS:
        if before[relative] != after[relative]:
            raise AssertionError(f"immutable owner drifted: {relative}")
    changes = []
    for relative in SELECTOR_PATHS:
        before_raw = _tree_entry(task8_8_tree, relative)[1]
        after_raw = _tree_entry(staged_tree, relative)[1]
        if before_raw == after_raw:
            raise AssertionError(f"selector did not change: {relative}")
        changes.append({
            "path": relative,
            "before_size": len(before_raw),
            "before_sha256": "sha256:" + hashlib.sha256(before_raw).hexdigest(),
            "after_size": len(after_raw),
            "after_sha256": "sha256:" + hashlib.sha256(after_raw).hexdigest(),
        })
    expected_source.update({
        "task9_selector_change_record": changes,
        "task9_selector_change_digest": _digest(changes),
    })
    if source != expected_source:
        raise AssertionError("Task9 source artifact differs from raw Git")

    schedule_outer = artifacts[SCHEDULE_NAME]
    if tuple(schedule_outer) != SCHEDULE_FIELDS:
        raise AssertionError("Task9 schedule fields drifted")
    schedule = validate_candidate_screen_schedule(
        build_candidate_screen_schedule(
            generation=E4_SOL_HIGH_GENERATION,
            tasks=DEFAULT_TASKS,
            arms=DEFAULT_ARMS,
        )
    )
    slots = schedule["slots"]
    if len(slots) != 40 or len({slot["slot_id"] for slot in slots}) != 40:
        raise AssertionError("Task9 Screen slots are not exact 40 unique")
    expected_schedule = {
        "record_type": "stage_d_e4_task9_screen_schedule_freeze_v1",
        "schema_version": 1,
        "authorization_phase": "screen",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "slot_count": 40,
        "candidate_schedule": schedule,
        "candidate_schedule_record_digest": _digest(schedule),
        "schedule_digest": schedule["schedule_digest"],
    }
    expected_schedule["self_digest"] = _digest(expected_schedule)
    if schedule_outer != expected_schedule:
        raise AssertionError("Task9 schedule artifact drifted")

    for name, phase, fixed in (
        (CANARY_NAME, "canary", (1, 0, 1, 0)),
        (SCREEN_NAME, "screen", (40, 1, 80, 1)),
    ):
        outer = artifacts[name]
        if tuple(outer) != HEADER_FIELDS:
            raise AssertionError(f"Task9 {phase} outer fields drifted")
        expected_slots = (
            [f"{E4_SOL_HIGH_GENERATION}/canary/1"]
            if phase == "canary"
            else [slot["slot_id"] for slot in slots]
        )
        expected_schedule_digest = (
            _digest({"authorization_phase": "canary", "schedule_slots": expected_slots})
            if phase == "canary"
            else schedule["schedule_digest"]
        )
        header = outer["ledger_header"]
        if type(header) is not dict or (
            header["phase_model_call_cap"],
            header["generation_call_count_before_phase"],
            header["attempt_record_cap"],
            header["per_slot_replacement_cap"],
        ) != fixed:
            raise AssertionError(f"Task9 {phase} caps drifted")
        expected_header = {
            "record_type": "stage_d_generation_phase_execution_ledger_header_v1",
            "schema_version": 1,
            "experiment_generation": E4_SOL_HIGH_GENERATION,
            "authorization_phase": phase,
            "schedule_slots": expected_slots,
            "schedule_digest": expected_schedule_digest,
            "phase_model_call_cap": fixed[0],
            "generation_model_call_cap": 41,
            "generation_call_count_before_phase": fixed[1],
            "attempt_record_cap": fixed[2],
            "per_slot_replacement_cap": fixed[3],
            "dormant_only": True,
        }
        expected_header["self_digest"] = _digest(expected_header)
        expected_outer = {
            "record_type": "stage_d_e4_task9_ledger_header_freeze_v1",
            "schema_version": 1,
            "authorization_phase": phase,
            "phase_id": f"{E4_SOL_HIGH_GENERATION}/{phase}",
            "phase_state": "unopened",
            "ledger_header": expected_header,
            "ledger_header_digest": expected_header["self_digest"],
            "permit_digest": None,
            "issue_event_digest": None,
            "first_reservation_intent_digest": None,
            "permit_consume_marker_self_digest": None,
        }
        expected_outer["self_digest"] = _digest(expected_outer)
        if outer != expected_outer:
            raise AssertionError(f"Task9 {phase} header artifact drifted")
```

Make `test_independent_raw_git_and_artifact_recompute` call this function with `EVIDENCE` and the explicit reviewed
Task8.8 arguments. Correct the existing cap tuple to the same four values shown above; it contains
`phase_model_call_cap`, `generation_call_count_before_phase`, `attempt_record_cap` and
`per_slot_replacement_cap` exactly once each.

In the generator define this exact staged-input order:

```python
STAGED_INPUT_PATHS = (
    "docs/superpowers/scripts/stage_d_e4_task9_freeze.py",
    "tools/ghb_phase1b/auth_route.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/generation_contract.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/manifest.py",
    "tools/ghb_phase1b/tests/test_auth_route.py",
    "tools/ghb_phase1b/tests/test_authorization_packet.py",
    "tools/ghb_phase1b/tests/test_coordinator.py",
    "tools/ghb_phase1b/tests/test_egress_integration.py",
    "tools/ghb_phase1b/tests/test_generation_contract.py",
    "tools/ghb_phase1b/tests/test_live_boundary.py",
    "tools/ghb_phase1b/tests/test_manifest.py",
    "tools/ghb_phase1b/tests/test_stage_d_security_regressions.py",
    "tools/ghb_phase1b/tests/test_task9_freeze.py",
    "tools/ghb_phase1b/tests/test_transport_canary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
```

In `test_task9_freeze.py`, define the same displayed tuple as the independent literal
`EXPECTED_STAGED_INPUT_PATHS`, assert
`stage_d_e4_task9_freeze.STAGED_INPUT_PATHS == EXPECTED_STAGED_INPUT_PATHS`, and use only the test literal for the
scope oracle below. The artifact-directory validator itself still must not import or call the generator.

Require exact scope-base commit/tree, `HEAD` equality, no unstaged diff for these 18 inputs, and exact cached diff
equal to this set before calling `git write-tree`. Remove acceptance of an already-existing same-byte output: the CLI
requires an existing, nonsymlink, completely empty output directory, and `_publish_atomic` rejects every preexisting
destination.

Run the exact ten modules before production edit:

```bash
set +e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" \
TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
TASK9_SCOPE_BASE_COMMIT="$TASK9_SCOPE_BASE_COMMIT" \
TASK9_SCOPE_BASE_TREE="$TASK9_SCOPE_BASE_TREE" \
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
  tools.ghb_phase1b.tests.test_task9_freeze \
  >.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task9-red.log 2>&1
red_exit=$?
set -e
test "$red_exit" -ne 0
sha256sum .superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task9-red.log
```

Expected: behavior RED because public selectors are still exact e3 and fresh artifacts do not exist; historical e3
fixtures remain GREEN. Record exact command/exit/failing FQNs/hash and zero effects. Generator, tests and Task9
identity/order assertions must already be present before the source switch.

- [ ] **Step 2: Make the exact 11 e4 assignments the last runtime/test edit**

Use `apply_patch` for exactly:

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

Expected: exact seven production paths; no deep function, Authority, ledger, adapter, closure helper or other runtime
changes. This is the last runtime/test byte edit. Any later runtime/test/generator edit invalidates the candidate and
restarts Task 5 from the reviewed scope base.

- [ ] **Step 3: Stage the real 18 inputs before generating anything**

```bash
set -euo pipefail
git add -- \
  docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  tools/ghb_phase1b/auth_route.py \
  tools/ghb_phase1b/authorization.py \
  tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/generation_contract.py \
  tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/manifest.py \
  tools/ghb_phase1b/tests/test_auth_route.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py \
  tools/ghb_phase1b/tests/test_coordinator.py \
  tools/ghb_phase1b/tests/test_egress_integration.py \
  tools/ghb_phase1b/tests/test_generation_contract.py \
  tools/ghb_phase1b/tests/test_live_boundary.py \
  tools/ghb_phase1b/tests/test_manifest.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py \
  tools/ghb_phase1b/tests/test_task9_freeze.py \
  tools/ghb_phase1b/tests/test_transport_canary.py \
  tools/ghb_phase1b/transport_canary.py
git diff --name-only -- > /tmp/task9-unstaged
test ! -s /tmp/task9-unstaged
git diff --cached --name-only "$TASK9_SCOPE_BASE_COMMIT" -- | sort \
  > /tmp/task9-staged.actual
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' \
  | sort > /tmp/task9-staged.expected
from tools.ghb_phase1b.tests.test_task9_freeze import EXPECTED_STAGED_INPUT_PATHS
for path in EXPECTED_STAGED_INPUT_PATHS:
    print(path)
PY
diff -u /tmp/task9-staged.expected /tmp/task9-staged.actual
```

Expected: exact 18 staged inputs and no unstaged input. Root3 and four artifacts are not staged yet.

- [ ] **Step 4: Build once into a fresh directory and validate without the generator**

```bash
set -euo pipefail
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
task9_output="$(mktemp -d -p "$report_dir" task9-build.XXXXXX)"
test -z "$(find "$task9_output" -mindepth 1 -maxdepth 1 -print -quit)"
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
  docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
  --source-root "$PWD" \
  --task8-8-commit "$TASK8_8_REVIEWED_COMMIT" \
  --task8-8-tree "$TASK8_8_REVIEWED_TREE" \
  --task9-scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" \
  --task9-scope-base-tree "$TASK9_SCOPE_BASE_TREE" \
  --output-dir "$task9_output"
find "$task9_output" -mindepth 1 -maxdepth 1 -type f -printf '%f\n' | sort \
  >"$report_dir/task9-build-files.actual"
printf '%s\n' \
  stage-d-e4-task9-canary-ledger-header.json \
  stage-d-e4-task9-screen-ledger-header.json \
  stage-d-e4-task9-screen-schedule-freeze.json \
  stage-d-e4-task9-source-freeze.json | sort \
  >"$report_dir/task9-build-files.expected"
diff -u "$report_dir/task9-build-files.expected" \
  "$report_dir/task9-build-files.actual"
TASK9_OUTPUT="$task9_output" \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" \
TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY'
import os
from pathlib import Path
from tools.ghb_phase1b.tests.test_task9_freeze import validate_artifact_directory
validate_artifact_directory(
    Path(os.environ["TASK9_OUTPUT"]),
    task8_8_commit=os.environ["TASK8_8_REVIEWED_COMMIT"],
    task8_8_tree=os.environ["TASK8_8_REVIEWED_TREE"],
)
print("independent fresh Task9 artifact validation PASS")
PY
sha256sum "$task9_output"/* | sort
printf '%s\n' "$task9_output" >"$report_dir/task9-build-path.txt"
```

Expected: exactly four canonical files; exact-eight source schema; Task8.8 review target/tree/closure; seven immutable
raw blobs equal; each of four selectors raw-byte different; exact 40 unique Screen slots; two exact headers; no
candidate/cache/old artifact/ignored report read. Retain the directory through review.

- [ ] **Step 5: Mechanically replace exact four tracked artifacts with `apply_patch`**

Generate a custom patch without writing tracked files, then apply it:

```bash
TASK9_OUTPUT="$task9_output" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' \
  >"$report_dir/task9-artifacts.patch"
import os
from pathlib import Path

root = Path("docs/superpowers/evidence")
source = Path(os.environ["TASK9_OUTPUT"])
names = (
    "stage-d-e4-task9-source-freeze.json",
    "stage-d-e4-task9-screen-schedule-freeze.json",
    "stage-d-e4-task9-canary-ledger-header.json",
    "stage-d-e4-task9-screen-ledger-header.json",
)
print("*** Begin Patch")
for name in names:
    old = (root / name).read_text(encoding="utf-8")
    new = (source / name).read_text(encoding="utf-8")
    assert "\n" not in old and "\n" not in new
    assert old != new
    print(f"*** Update File: {root / name}")
    print("@@")
    print("-" + old)
    print("+" + new)
print("*** End Patch")
PY
apply_patch <"$report_dir/task9-artifacts.patch"
for name in \
  stage-d-e4-task9-source-freeze.json \
  stage-d-e4-task9-screen-schedule-freeze.json \
  stage-d-e4-task9-canary-ledger-header.json \
  stage-d-e4-task9-screen-ledger-header.json
do
  cmp "$task9_output/$name" "docs/superpowers/evidence/$name"
done
git add -- docs/superpowers/evidence/stage-d-e4-task9-*.json
```

Expected: exact byte equality and no fifth artifact. Rerun the independent directory validator against both the fresh
directory and a temporary directory populated from the four tracked bytes; both pass.

- [ ] **Step 6: Run Task9 GREEN, full, security, compile, scope and protected-zero gates**

Run a fresh plain ten-module GREEN command, without the Step 1 RED wrapper or `red_exit` assertion, then run the full,
security and compile gates:

```bash
set -e
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" \
TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
TASK9_SCOPE_BASE_COMMIT="$TASK9_SCOPE_BASE_COMMIT" \
TASK9_SCOPE_BASE_TREE="$TASK9_SCOPE_BASE_TREE" \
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
  tools.ghb_phase1b.tests.test_task9_freeze \
  >.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task9-green.log 2>&1
sha256sum .superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration/task9-green.log
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py'
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
for path in sorted(Path("tools/ghb_phase1b").rglob("*.py")):
    compile(path.read_bytes(), str(path), "exec")
print("compile PASS")
PY
```

Expected: full exit `0`, exact `871/skipped=2`, all Task9 tests PASS, `LIVE=e4`, e3 historical-only, Authority
execution locked, and all Adapter/subprocess/socket/provider/network/model effects zero.

Use `apply_patch` for root3 bookkeeping only, stage root3, and require the exact Task9 changed-path set:
seven production + ten tests + generator + four artifacts + root3 = exact `25`. Seven immutable owners are raw-blob
equal to Task8.8; exact four selector owners are raw-byte unequal; no fifth owner changes. Starter-pack and benchmark
are zero diff. Scan tracked artifacts recursively for Task9 own staged/tree/commit identity and reject any match.

- [ ] **Step 7: Commit, postcommit-recompute and review the freeze**

```bash
git diff --cached --check
git commit -m "feat(stage-d): freeze e4 source candidate"
test "$(git rev-parse HEAD^)" = "$TASK9_SCOPE_BASE_COMMIT"
test "$(git show -s --format=%s HEAD)" = \
  "feat(stage-d): freeze e4 source candidate"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

Resolve `TASK9_FREEZE_COMMIT/TREE`, recompute all four artifacts from that commit tree and the reviewed Task8.8 tree,
and require postcommit records equal the accepted staged records. Write commit/tree association only to ignored
`task9-report.md`. One fresh source/freeze review must return `0/0/0`.

If fresh build/validation fails, retain its log and abandon that temporary output. If replacement or any later
runtime/test/generator/artifact check fails, use `apply_patch` with the exact saved inverse patch to restore the
reviewed scope-base tracked state, prove a zero diff, and restart Step 1. Old artifacts are never a retry seed.

---

### Task 6: Build Task10 evidence from a detached clean clone and record its independent review

**Files:**

- Replace in evidence commit:
  `docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json`,
  `docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json`,
  `docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json`,
  `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review-handoff.md`
- Modify in evidence commit: `task_plan.md`, `findings.md`, `progress.md`
- Replace in review commit:
  `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json`
- Modify in review commit: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `task10-clone-path.txt`, `task10-generate-summary.json`,
  `task10-evidence.patch`, `task10-review-candidate.json`, `task10-review.patch`, `task10-report.md`
- Forbidden: all runtime/tests, Task8.8/Task9 artifacts, generator, starter-pack and benchmark

**Interfaces:**

- Consumes: reviewed `TASK9_FREEZE_COMMIT/TREE`, `TASK9_SCOPE_BASE_COMMIT/TREE` and
  `TASK8_8_REVIEWED_COMMIT/TREE`.
- Produces: `TASK10_EVIDENCE_COMMIT/TREE` whose exact parent is Task9, then
  `TASK10_REVIEWED_SOURCE_COMMIT/TREE` containing a PASS review and eligible only to request the existing Task11 push.

- [ ] **Step 1: Create an independent no-remote detached clone and run the second implementation**

```bash
set -euo pipefail
require_commit_tree TASK9_FREEZE_COMMIT TASK9_FREEZE_TREE
require_commit_tree TASK9_SCOPE_BASE_COMMIT TASK9_SCOPE_BASE_TREE
require_commit_tree TASK8_8_REVIEWED_COMMIT TASK8_8_REVIEWED_TREE
test "$(git rev-parse HEAD)" = "$TASK9_FREEZE_COMMIT"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
task10_root="$(mktemp -d -p "$report_dir" task10-clone.XXXXXX)"
git clone --no-local --no-hardlinks --no-checkout "$PWD" "$task10_root/repo"
git -C "$task10_root/repo" remote remove origin
git -C "$task10_root/repo" checkout --detach "$TASK9_FREEZE_COMMIT"
git -C "$task10_root/repo" branch -D main
test "$(git -C "$task10_root/repo" rev-parse HEAD)" = "$TASK9_FREEZE_COMMIT"
test -z "$(git -C "$task10_root/repo" status --porcelain=v1)"
test -z "$(git -C "$task10_root/repo" remote)"
test -z "$(git -C "$task10_root/repo" branch --format='%(refname)')"
mkdir "$task10_root/out"
printf '%s\n' "$task10_root/repo" >"$report_dir/task10-clone-path.txt"
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
  "$task10_root/repo/docs/evidence/stage_d_e4_clean_source_verifier.py" generate \
  --repo "$task10_root/repo" \
  --freeze-commit "$TASK9_FREEZE_COMMIT" \
  --freeze-tree "$TASK9_FREEZE_TREE" \
  --scope-base-commit "$TASK9_SCOPE_BASE_COMMIT" \
  --scope-base-tree "$TASK9_SCOPE_BASE_TREE" \
  --baseline-commit "$TASK8_8_REVIEWED_COMMIT" \
  --baseline-tree "$TASK8_8_REVIEWED_TREE" \
  --binding-out "$task10_root/out/binding.json" \
  --receipt-out "$task10_root/out/receipt.json" \
  --manifest-out "$task10_root/out/manifest.json" \
  | tee "$report_dir/task10-generate-summary.json"
```

Expected: detached exact freeze, no remote/branch/status; second implementation directly parses Git objects; full
receipt is exact `test_count=871/executed_count=869/skip_count=2/status=passed/exit_code=0`; binding v2 names the freeze parent, Task8.8 reviewed baseline and three
canonical digests, never the evidence commit's own identity. Local clone creation uses no network.

- [ ] **Step 2: Independently validate the generated bytes and negative mutations**

Run the parameterized verifier test module in the clone, then call `verify_evidence_package` with all six identities
and the three temporary outputs while replaying the receipt:

```bash
(
  cd "$task10_root/repo"
  PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
    docs.evidence.test_stage_d_e4_clean_source_verifier -v
)
TASK10_REPO="$task10_root/repo" TASK10_OUT="$task10_root/out" \
TASK9_FREEZE_COMMIT="$TASK9_FREEZE_COMMIT" TASK9_FREEZE_TREE="$TASK9_FREEZE_TREE" \
TASK9_SCOPE_BASE_COMMIT="$TASK9_SCOPE_BASE_COMMIT" TASK9_SCOPE_BASE_TREE="$TASK9_SCOPE_BASE_TREE" \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY'
import os
import sys
from pathlib import Path
repo = Path(os.environ["TASK10_REPO"])
sys.path.insert(0, str(repo / "docs/evidence"))
from stage_d_e4_clean_source_verifier import verify_evidence_package
result = verify_evidence_package(
    repo,
    freeze_commit=os.environ["TASK9_FREEZE_COMMIT"],
    freeze_tree=os.environ["TASK9_FREEZE_TREE"],
    scope_base_commit=os.environ["TASK9_SCOPE_BASE_COMMIT"],
    scope_base_tree=os.environ["TASK9_SCOPE_BASE_TREE"],
    reviewed_baseline_commit=os.environ["TASK8_8_REVIEWED_COMMIT"],
    reviewed_baseline_tree=os.environ["TASK8_8_REVIEWED_TREE"],
    binding_path=Path(os.environ["TASK10_OUT"]) / "binding.json",
    manifest_path=Path(os.environ["TASK10_OUT"]) / "manifest.json",
    receipt_path=Path(os.environ["TASK10_OUT"]) / "receipt.json",
    replay_receipt=True,
)
assert result == {"binding_verified": True, "source_manifest_verified": True,
                  "test_receipt_verified": True}
print("Task10 independent package replay PASS")
PY
```

The existing verifier test methods, extended in Task 3 without changing their FQNs, mutate freeze parent/tree,
scope base, baseline, one immutable blob, each selector relation, every manifest/receipt digest and one own-identity
field; the command above requires every mutation to reject.

Expected: all tests PASS, every mutation rejects, external counters remain zero.

- [ ] **Step 3: Apply the three canonical records and review handoff, then create the evidence child**

Generate a custom patch without writing tracked files, mapping `binding.json`, `manifest.json` and `receipt.json` to
the exact three tracked paths. `canonical_json_bytes` and all tracked Task10 JSON records use zero trailing LF; the
script rejects any actual LF byte and emits a complete custom patch without adding one to tracked data. Only
`apply_patch` may replace the tracked records:

```bash
TASK10_OUT="$task10_root/out" REPORT_DIR="$report_dir" python3 - <<'PY'
import json
import os
from pathlib import Path

repo = Path.cwd()
out = Path(os.environ["TASK10_OUT"])
patch_path = Path(os.environ["REPORT_DIR"]) / "task10-evidence.patch"
pairs = (
    (out / "binding.json", repo / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json"),
    (out / "manifest.json", repo / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json"),
    (out / "receipt.json", repo / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json"),
)
lines = ["*** Begin Patch"]
for source, target in pairs:
    old = target.read_bytes()
    new = source.read_bytes()
    assert old.count(b"\n") == 0
    assert new.count(b"\n") == 0
    expected = json.dumps(
        json.loads(new), sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    assert new == expected
    assert old != new
    lines.extend((
        f"*** Update File: {target.relative_to(repo)}", "@@",
        "-" + old.decode("utf-8"), "+" + new.decode("utf-8"),
    ))
lines.append("*** End Patch")
patch_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
apply_patch <"$report_dir/task10-evidence.patch"
cmp "$task10_root/out/binding.json" \
  docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json
cmp "$task10_root/out/manifest.json" \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json
cmp "$task10_root/out/receipt.json" \
  docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json
```

Update the review-handoff Markdown and root3 with `apply_patch`, including exact identities, command, counts and output
digests but no secret or external claim.

```bash
git diff --name-only | sort > /tmp/task10-evidence.actual
printf '%s\n' \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-review-handoff.md \
  docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json \
  docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json \
  findings.md progress.md task_plan.md | sort > /tmp/task10-evidence.expected
diff -u /tmp/task10-evidence.expected /tmp/task10-evidence.actual
git diff --exit-code "$TASK9_FREEZE_COMMIT" -- \
  tools/ghb_phase1b docs/superpowers/evidence docs/superpowers/scripts \
  docs/evidence/stage_d_e4_clean_source_verifier.py \
  docs/evidence/test_stage_d_e4_clean_source_verifier.py \
  starter-pack experiments/generic-harness-benchmark
git diff --check
git add -- $(cat /tmp/task10-evidence.expected)
git commit -m "docs(stage-d): record e4 clean source evidence"
test "$(git rev-parse HEAD^)" = "$TASK9_FREEZE_COMMIT"
```

Expected: evidence commit is Task9's exact child, exact seven changed paths, no runtime/source/artifact drift. Resolve
and record `TASK10_EVIDENCE_COMMIT/TREE`.

- [ ] **Step 4: Obtain the source/evidence review and record it in a separate commit**

One fresh no-context source/evidence review targets the exact evidence commit/tree and must return
Spec/Quality PASS `0/0/0`, with the existing closed review schema represented as
`critical_findings=0`, `important_findings=0`, `unresolved_findings=[]`. Build canonical
`stage_d_e4_clean_source_evidence_review_v1` bytes from that actual verdict, the evidence commit/tree, Task9/Task8.8
identities and the exact binding/manifest/receipt digests. Set
`eligible_to_request_separate_push_authorization=true`, `push_authorized=false` and
`external_actions_performed=false`. Use `apply_patch` to replace the tracked review JSON and update root3.

```bash
test -n "${TASK10_REVIEWER_ID:-}"
TASK10_REVIEWER_ID="$TASK10_REVIEWER_ID" \
TASK10_EVIDENCE_COMMIT="$TASK10_EVIDENCE_COMMIT" \
TASK10_EVIDENCE_TREE="$TASK10_EVIDENCE_TREE" \
REPORT_DIR="$report_dir" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path

def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")

repo = Path.cwd()
binding_path = repo / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json"
manifest_path = repo / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json"
receipt_path = repo / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json"
binding_raw = binding_path.read_bytes()
binding = json.loads(binding_raw)
manifest = json.loads(manifest_path.read_bytes())
receipt = json.loads(receipt_path.read_bytes())
body = {
    "baseline_closure_digest": binding["baseline_closure_digest"],
    "binding_digest": "sha256:" + hashlib.sha256(binding_raw).hexdigest(),
    "critical_findings": 0,
    "eligible_to_request_separate_push_authorization": True,
    "evidence_commit_oid": os.environ["TASK10_EVIDENCE_COMMIT"],
    "evidence_tree_oid": os.environ["TASK10_EVIDENCE_TREE"],
    "external_actions_performed": False,
    "freeze_commit_oid": binding["freeze_commit_oid"],
    "freeze_tree_oid": binding["freeze_tree_oid"],
    "important_findings": 0,
    "post_switch_closure_digest": binding["post_switch_closure_digest"],
    "push_authorized": False,
    "record_type": "stage_d_e4_clean_source_evidence_review_v1",
    "reviewer_id": os.environ["TASK10_REVIEWER_ID"],
    "schema_version": 1,
    "selector_change_digest": binding["selector_change_digest"],
    "source_manifest_digest": manifest["digest"],
    "task8_8_baseline_commit_oid": binding["task8_8_baseline_commit_oid"],
    "task8_8_baseline_tree_oid": binding["task8_8_baseline_tree_oid"],
    "test_receipt_digest": receipt["digest"],
    "unresolved_findings": [],
    "verdict": "PASS",
}
body["digest"] = "sha256:" + hashlib.sha256(canonical(body)).hexdigest()
candidate = Path(os.environ["REPORT_DIR"]) / "task10-review-candidate.json"
candidate.write_bytes(canonical(body))
PY
REPORT_DIR="$report_dir" python3 - <<'PY'
import json
import os
from pathlib import Path

repo = Path.cwd()
source = Path(os.environ["REPORT_DIR"]) / "task10-review-candidate.json"
target = repo / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json"
old = target.read_bytes()
new = source.read_bytes()
assert old.count(b"\n") == 0
assert new.count(b"\n") == 0
assert new == json.dumps(
    json.loads(new), sort_keys=True, separators=(",", ":"),
    ensure_ascii=False, allow_nan=False,
).encode("utf-8")
assert old != new
patch = "\n".join((
    "*** Begin Patch", f"*** Update File: {target.relative_to(repo)}", "@@",
    "-" + old.decode("utf-8"), "+" + new.decode("utf-8"), "*** End Patch", "",
))
(Path(os.environ["REPORT_DIR"]) / "task10-review.patch").write_text(patch, encoding="utf-8")
PY
apply_patch <"$report_dir/task10-review.patch"
cmp "$report_dir/task10-review-candidate.json" \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json

git diff --name-only | sort > /tmp/task10-review.actual
printf '%s\n' \
  docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json \
  findings.md progress.md task_plan.md | sort > /tmp/task10-review.expected
diff -u /tmp/task10-review.expected /tmp/task10-review.actual
git diff --exit-code "$TASK10_EVIDENCE_COMMIT" -- \
  tools/ghb_phase1b docs/superpowers/evidence docs/superpowers/scripts \
  starter-pack experiments/generic-harness-benchmark
git add -- $(cat /tmp/task10-review.expected)
git commit -m "docs(stage-d): record e4 local source review"
test "$(git rev-parse HEAD^)" = "$TASK10_EVIDENCE_COMMIT"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

Expected: exact-four review successor. Resolve it as `TASK10_REVIEWED_SOURCE_COMMIT/TREE`. This authorizes only the
already-scoped Task11 push request; it is not host/Authority/Canary/Screen authorization.

---

### Task 7: Push the exact reviewed source without force and create the exact remote-review child

**Files:**

- Replace exact:
  `docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json`
- Create ignored: `task11-operator-packet.md`, `task11-object-manifest.txt`, `task11-object-manifest-summary.txt`,
  `task11-remote-review-candidate.json`, `task11-report.md`
- Forbidden in the remote-review child: root3, runtime/tests, all other evidence/artifacts, starter-pack, benchmark

**Interfaces:**

- Consumes: existing authorization for exact remote `origin`, URL
  `ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git` and ref `refs/heads/main`, plus reviewed local
  source `TASK10_REVIEWED_SOURCE_COMMIT/TREE`.
- Produces: one non-force fast-forward push whose exact source is
  `TASK11_PUSHED_COMMIT/TREE == TASK10_REVIEWED_SOURCE_COMMIT/TREE`, then evidence-only
  `TASK11_REVIEW_COMMIT/TREE` whose sole parent is the pushed commit and whose raw diff is exact-one status `M` path.

- [ ] **Step 1: Freeze the operator packet and prove a fast-forward before push**

```bash
set -euo pipefail
require_commit_tree TASK10_REVIEWED_SOURCE_COMMIT TASK10_REVIEWED_SOURCE_TREE
require_commit_tree TASK10_EVIDENCE_COMMIT TASK10_EVIDENCE_TREE
require_commit_tree TASK9_FREEZE_COMMIT TASK9_FREEZE_TREE
test "$(git rev-parse HEAD)" = "$TASK10_REVIEWED_SOURCE_COMMIT"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
test "$(git config --get remote.origin.url)" = \
  "ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git"
remote_line="$(git ls-remote --heads origin refs/heads/main)"
test "$(printf '%s\n' "$remote_line" | wc -l)" -eq 1
TASK11_STARTING_REMOTE_OID="${remote_line%%[[:space:]]*}"
test "${#TASK11_STARTING_REMOTE_OID}" -eq 40
git merge-base --is-ancestor "$TASK11_STARTING_REMOTE_OID" \
  "$TASK10_REVIEWED_SOURCE_COMMIT"
```

Write `task11-operator-packet.md` with the exact command, start OID, local OID/tree, remote/ref/URL, allowed commit
range, `force=false` and all non-push external counters `0`. Expected: fast-forward is mechanically true. A missing,
different or non-ancestor tip stops without push.

- [ ] **Step 2: Perform the one exact non-force push and verify the remote tip**

```bash
git push --no-force origin \
  "$TASK10_REVIEWED_SOURCE_COMMIT:refs/heads/main"
remote_after="$(git ls-remote --heads origin refs/heads/main)"
test "${remote_after%%[[:space:]]*}" = "$TASK10_REVIEWED_SOURCE_COMMIT"
TASK11_PUSHED_COMMIT="$TASK10_REVIEWED_SOURCE_COMMIT"
TASK11_PUSHED_TREE="$TASK10_REVIEWED_SOURCE_TREE"
```

Expected: one fast-forward push, never force; remote exact OID/tree equal the reviewed local source. No deployment,
host/Home, Authority, provider/model or live action occurs.

- [ ] **Step 3: Review a fresh remote clone and build a truthful object manifest**

Clone the exact remote/ref into a fresh temporary directory, detach at the pushed OID, remove its remote/local branch,
require clean status, and rerun Task10's parameterized evidence-package verification there:

```bash
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
remote_root="$(mktemp -d -p "$report_dir" task11-remote.XXXXXX)"
git clone --no-checkout --single-branch --branch main \
  ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git \
  "$remote_root/repo"
git -C "$remote_root/repo" checkout --detach "$TASK11_PUSHED_COMMIT"
git -C "$remote_root/repo" branch -D main
git -C "$remote_root/repo" remote remove origin
test "$(git -C "$remote_root/repo" rev-parse HEAD)" = "$TASK11_PUSHED_COMMIT"
test "$(git -C "$remote_root/repo" rev-parse HEAD^{tree})" = "$TASK11_PUSHED_TREE"
test -z "$(git -C "$remote_root/repo" status --porcelain=v1)"
test -z "$(git -C "$remote_root/repo" remote)"
test -z "$(git -C "$remote_root/repo" branch --format='%(refname)')"
```

Run this read-only parameterized package check against the remote bytes:

```bash
TASK11_REMOTE_REPO="$remote_root/repo" \
TASK9_FREEZE_COMMIT="$TASK9_FREEZE_COMMIT" TASK9_FREEZE_TREE="$TASK9_FREEZE_TREE" \
TASK9_SCOPE_BASE_COMMIT="$TASK9_SCOPE_BASE_COMMIT" TASK9_SCOPE_BASE_TREE="$TASK9_SCOPE_BASE_TREE" \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY'
import os
import sys
from pathlib import Path
repo = Path(os.environ["TASK11_REMOTE_REPO"])
sys.path.insert(0, str(repo / "docs/evidence"))
from stage_d_e4_clean_source_verifier import verify_evidence_package
result = verify_evidence_package(
    repo,
    freeze_commit=os.environ["TASK9_FREEZE_COMMIT"],
    freeze_tree=os.environ["TASK9_FREEZE_TREE"],
    scope_base_commit=os.environ["TASK9_SCOPE_BASE_COMMIT"],
    scope_base_tree=os.environ["TASK9_SCOPE_BASE_TREE"],
    reviewed_baseline_commit=os.environ["TASK8_8_REVIEWED_COMMIT"],
    reviewed_baseline_tree=os.environ["TASK8_8_REVIEWED_TREE"],
    binding_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json",
    manifest_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json",
    receipt_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json",
    replay_receipt=False,
)
assert result == {"binding_verified": True, "source_manifest_verified": True,
                  "test_receipt_verified": True}
print("remote Task10 package verification PASS")
PY
```

Expected: `binding/source_manifest/test_receipt=True` without trusting the local worktree.
Build `task11-object-manifest.txt` with this exact environment-bound command:

```bash
TASK11_REMOTE_REPO="$remote_root/repo" \
TASK11_STARTING_REMOTE_OID="$TASK11_STARTING_REMOTE_OID" \
TASK11_PUSHED_COMMIT="$TASK11_PUSHED_COMMIT" \
TASK11_OBJECT_MANIFEST="$report_dir/task11-object-manifest.txt" \
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' \
  | tee "$report_dir/task11-object-manifest-summary.txt"
import hashlib
import os
import subprocess

repo = os.environ["TASK11_REMOTE_REPO"]
start = os.environ["TASK11_STARTING_REMOTE_OID"]
pushed = os.environ["TASK11_PUSHED_COMMIT"]
rows = subprocess.check_output(
    ["git", "rev-list", "--objects", f"{start}..{pushed}"], cwd=repo
).splitlines()
closed = []
for row in sorted(set(rows)):
    oid, _, path = row.partition(b" ")
    object_type, size = subprocess.check_output(
        ["git", "cat-file", "--batch-check=%(objecttype) %(objectsize)"],
        input=oid + b"\n", cwd=repo,
    ).strip().split(b" ")
    closed.append(oid + b"\0" + object_type + b"\0" + size + b"\0" + path + b"\n")
payload = b"".join(closed)
digest = "sha256:" + hashlib.sha256(payload).hexdigest()
open(os.environ["TASK11_OBJECT_MANIFEST"], "wb").write(payload)
print(f"allowed_object_count={len(closed)}")
print(f"allowed_object_manifest_digest={digest}")
PY
TASK11_ALLOWED_OBJECT_COUNT="$(sed -n 's/^allowed_object_count=//p' \
  "$report_dir/task11-object-manifest-summary.txt")"
TASK11_ALLOWED_OBJECT_MANIFEST_DIGEST="$(sed -n \
  's/^allowed_object_manifest_digest=//p' \
  "$report_dir/task11-object-manifest-summary.txt")"
TASK11_ALLOWED_COMMIT_COUNT="$(git -C "$remote_root/repo" rev-list --count \
  "$TASK11_STARTING_REMOTE_OID..$TASK11_PUSHED_COMMIT")"
test "$TASK11_ALLOWED_OBJECT_COUNT" -gt 0
test "$TASK11_ALLOWED_COMMIT_COUNT" -gt 0
printf '%s\n' "$TASK11_ALLOWED_OBJECT_MANIFEST_DIGEST" \
  | grep -Ex 'sha256:[0-9a-f]{64}'
```

The three validated variables supply the exact object count/digest and `allowed_commit_count`. The fresh remote reviewer must return
`0/0/0`, verify the Task10 evidence pair, freeze pair, exact source/runtime and protected-zero, and report all
Authority/Canary/host/model/provider/Screen actions `0`.

- [ ] **Step 4: Build and apply the exact remote-review record**

Build canonical `stage_d_e4_remote_source_review_v1` version `1` with only these fields:

```text
allowed_commit_count,allowed_object_count,allowed_object_manifest_digest,authority_actions,canary_actions,
critical_findings,digest,evidence_commit_oid,evidence_tree_oid,fast_forward,force_push,freeze_commit_oid,
freeze_tree_oid,host_actions,important_findings,local_review_commit_oid,local_review_tree_oid,model_actions,
provider_actions,push_performed,record_type,remote_clone_verified,remote_name,remote_ref,remote_tip_oid,
remote_tip_tree_oid,remote_url,reviewer_id,schema_version,screen_actions,starting_remote_oid,unresolved,verdict
```

It records the actual starting OID, `origin`/URL/ref, pushed OID/tree, Task10 evidence pair, Task9 freeze
pair, manifest count/digest, actual reviewer ID, `push_performed=true`,
`remote_clone_verified=true`, `fast_forward=true`, `force_push=false`, `verdict=PASS`,
critical/important `0/0` and `unresolved=[]`. All other action counters are zero. Its
`local_review_commit_oid/tree` and `remote_tip_oid/tree` equal the pushed pair, never the future review child.

After setting `TASK11_REVIEWER_ID` to the actual reviewer identity, generate canonical bytes:

```bash
: "${TASK11_REVIEWER_ID:?actual remote reviewer identity required}"
TASK11_STARTING_REMOTE_OID="$TASK11_STARTING_REMOTE_OID" \
TASK11_PUSHED_COMMIT="$TASK11_PUSHED_COMMIT" TASK11_PUSHED_TREE="$TASK11_PUSHED_TREE" \
TASK10_EVIDENCE_COMMIT="$TASK10_EVIDENCE_COMMIT" TASK10_EVIDENCE_TREE="$TASK10_EVIDENCE_TREE" \
TASK9_FREEZE_COMMIT="$TASK9_FREEZE_COMMIT" TASK9_FREEZE_TREE="$TASK9_FREEZE_TREE" \
TASK11_ALLOWED_COMMIT_COUNT="$TASK11_ALLOWED_COMMIT_COUNT" \
TASK11_ALLOWED_OBJECT_COUNT="$TASK11_ALLOWED_OBJECT_COUNT" \
TASK11_ALLOWED_OBJECT_MANIFEST_DIGEST="$TASK11_ALLOWED_OBJECT_MANIFEST_DIGEST" \
TASK11_REVIEWER_ID="$TASK11_REVIEWER_ID" \
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' \
  >"$report_dir/task11-remote-review-candidate.json"
import hashlib
import json
import os

body = {
    "allowed_commit_count": int(os.environ["TASK11_ALLOWED_COMMIT_COUNT"]),
    "allowed_object_count": int(os.environ["TASK11_ALLOWED_OBJECT_COUNT"]),
    "allowed_object_manifest_digest": os.environ["TASK11_ALLOWED_OBJECT_MANIFEST_DIGEST"],
    "authority_actions": 0,
    "canary_actions": 0,
    "critical_findings": 0,
    "evidence_commit_oid": os.environ["TASK10_EVIDENCE_COMMIT"],
    "evidence_tree_oid": os.environ["TASK10_EVIDENCE_TREE"],
    "fast_forward": True,
    "force_push": False,
    "freeze_commit_oid": os.environ["TASK9_FREEZE_COMMIT"],
    "freeze_tree_oid": os.environ["TASK9_FREEZE_TREE"],
    "host_actions": 0,
    "important_findings": 0,
    "local_review_commit_oid": os.environ["TASK11_PUSHED_COMMIT"],
    "local_review_tree_oid": os.environ["TASK11_PUSHED_TREE"],
    "model_actions": 0,
    "provider_actions": 0,
    "push_performed": True,
    "record_type": "stage_d_e4_remote_source_review_v1",
    "remote_clone_verified": True,
    "remote_name": "origin",
    "remote_ref": "refs/heads/main",
    "remote_tip_oid": os.environ["TASK11_PUSHED_COMMIT"],
    "remote_tip_tree_oid": os.environ["TASK11_PUSHED_TREE"],
    "remote_url": "ssh://git@ssh.github.com:443/sendream/codex-workflow-starter.git",
    "reviewer_id": os.environ["TASK11_REVIEWER_ID"],
    "schema_version": 1,
    "screen_actions": 0,
    "starting_remote_oid": os.environ["TASK11_STARTING_REMOTE_OID"],
    "unresolved": [],
    "verdict": "PASS",
}
canonical = lambda value: json.dumps(
    value, sort_keys=True, separators=(",", ":"),
    ensure_ascii=False, allow_nan=False,
).encode("utf-8")
body["digest"] = "sha256:" + hashlib.sha256(canonical(body)).hexdigest()
print(canonical(body).decode("utf-8"), end="")
PY
```

Generate the one-line replacement patch and persist only through `apply_patch`:

```bash
TASK11_CANDIDATE="$report_dir/task11-remote-review-candidate.json" \
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY' \
  >"$report_dir/task11-remote-review.patch"
import os
from pathlib import Path
target = Path("docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json")
old = target.read_text(encoding="utf-8")
new = Path(os.environ["TASK11_CANDIDATE"]).read_text(encoding="utf-8")
assert "\n" not in old and "\n" not in new and old != new
print("*** Begin Patch")
print(f"*** Update File: {target}")
print("@@")
print("-" + old)
print("+" + new)
print("*** End Patch")
PY
apply_patch <"$report_dir/task11-remote-review.patch"
cmp "$report_dir/task11-remote-review-candidate.json" \
  docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json
```

Commit the exact one-path replacement:

```bash
test "$(git status --short --untracked-files=no | cut -c1-3)" = " M "
test "$(git status --short --untracked-files=no | cut -c4-)" = \
  "docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json"
git diff --check
git add -- docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json
git commit -m "docs(stage-d): record e4 remote source review"
test "$(git rev-parse HEAD^)" = "$TASK11_PUSHED_COMMIT"
test "$(git diff-tree --no-commit-id --name-status -r HEAD)" = \
  "M	docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json"
```

Verify both parent/child entries, bytes, OIDs and canonical digests mechanically:

```bash
path=docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json
git ls-tree HEAD^ -- "$path" | grep -Ex \
  '100644 blob [0-9a-f]{40}[[:space:]]+docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json'
git ls-tree HEAD -- "$path" | grep -Ex \
  '100644 blob [0-9a-f]{40}[[:space:]]+docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json'
test "$(git rev-parse "HEAD^:$path")" != "$(git rev-parse "HEAD:$path")"
! cmp -s <(git show "HEAD^:$path") <(git show "HEAD:$path")
TASK11_RECORD_PATH="$path" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import hashlib
import json
import os
import subprocess
path = os.environ["TASK11_RECORD_PATH"]
def load(rev):
    raw = subprocess.check_output(["git", "show", f"{rev}:{path}"])
    value = json.loads(raw)
    assert raw == json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode()
    digest = value.pop("digest")
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode()
    assert digest == "sha256:" + hashlib.sha256(canonical).hexdigest()
    return digest
assert load("HEAD^") != load("HEAD")
print("Task11 parent/child canonical digest difference PASS")
PY
```

Resolve `TASK11_REVIEW_COMMIT/TREE`. Do not push or execute this evidence-only child. Any `A/D/R/C`,
mode/type/unchanged/extra path, record tip pointing at the child, failed remote review or force requirement stops before
Task 8.

---

### Task 8: Close the fresh exact-871 local gate and hand off to existing Task12–15

**Files:**

- Modify exact bookkeeping successor: `task_plan.md`, `findings.md`, `progress.md`
- Create ignored: `post-task11-full0.log`, `post-task11-gates.log`, `source-handoff-report.md`
- Forbidden: every runtime/test/artifact/generator/verifier/evidence path, starter-pack and benchmark

**Interfaces:**

- Consumes: pushed executable source `TASK11_PUSHED_COMMIT/TREE` and evidence-only
  `TASK11_REVIEW_COMMIT/TREE`.
- Produces: one exact-three docs bookkeeping child
  `docs(stage-d): hand off reviewed source to Task12` after full0 and a combined readiness review.
- Hands off, without rewriting: existing Task12 packet build/review and Task12–15 contracts in
  `docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md` and the Task12P successor design/plan.

- [ ] **Step 1: Run the unfiltered full0 from a fresh detached no-remote copy of the pushed source**

```bash
set -euo pipefail
require_commit_tree TASK11_PUSHED_COMMIT TASK11_PUSHED_TREE
require_commit_tree TASK11_REVIEW_COMMIT TASK11_REVIEW_TREE
test "$(git rev-parse "$TASK11_REVIEW_COMMIT^")" = "$TASK11_PUSHED_COMMIT"
report_dir="$PWD/.superpowers/sdd/2026-08-13-stage-d-e4-preswitch-restoration"
full0_root="$(mktemp -d -p "$report_dir" full0-clone.XXXXXX)"
git clone --no-local --no-hardlinks --no-checkout "$PWD" "$full0_root/repo"
git -C "$full0_root/repo" remote remove origin
git -C "$full0_root/repo" checkout --detach "$TASK11_PUSHED_COMMIT"
git -C "$full0_root/repo" branch -D main
test -z "$(git -C "$full0_root/repo" remote)"
test -z "$(git -C "$full0_root/repo" branch --format='%(refname)')"
test -z "$(git -C "$full0_root/repo" status --porcelain=v1)"
set +e
(
  cd "$full0_root/repo"
  PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
    -s tools/ghb_phase1b/tests -p 'test_*.py'
) >"$report_dir/post-task11-full0.log" 2>&1
full0_exit=$?
set -e
test "$full0_exit" -eq 0
sha256sum "$report_dir/post-task11-full0.log"
FULL0_LOG="$report_dir/post-task11-full0.log" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import os
import re
from pathlib import Path
payload = Path(os.environ["FULL0_LOG"]).read_text(encoding="utf-8")
ran = re.findall(r"^Ran .+$", payload, re.MULTILINE)
assert len(ran) == 1 and re.fullmatch(r"Ran 871 tests in [0-9.]+s", ran[0])
summary = re.findall(r"^(?:OK|FAILED)(?: .*)?$", payload, re.MULTILINE)
assert summary == ["OK (skipped=2)"], summary
assert not re.search(r"^(?:FAIL|ERROR):", payload, re.MULTILINE)
print("post-Task11 exact871/skipped2/exit0 PASS")
PY
```

Expected: exact `871`, `skipped=2`, exit `0`, no Task9 sentinel and no network/external effect.

- [ ] **Step 2: Run security, compile, side-effect and evidence gates**

In the same detached source run:

```bash
(
  cd "$full0_root/repo"
  PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
    tools.ghb_phase1b.tests.test_external_execution_lock \
    tools.ghb_phase1b.tests.test_formal_hard_deny \
    tools.ghb_phase1b.tests.test_stage_d_security_regressions \
    tools.ghb_phase1b.tests.test_e4_phase_security_mutations
  PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
for path in sorted(Path("tools/ghb_phase1b").rglob("*.py")):
    compile(path.read_bytes(), str(path), "exec")
for path in (
    Path("docs/evidence/stage_d_e4_clean_source_verifier.py"),
    Path("docs/superpowers/scripts/stage_d_e4_task9_freeze.py"),
):
    compile(path.read_bytes(), str(path), "exec")
print("security/compile PASS")
PY
) | tee "$report_dir/post-task11-gates.log"
```

Recompute Task8.8/Task9/Task10 in the detached source, then validate the Task11 child from the current local object DB:

```bash
FULL0_REPO="$full0_root/repo" \
TASK9_FREEZE_COMMIT="$TASK9_FREEZE_COMMIT" TASK9_FREEZE_TREE="$TASK9_FREEZE_TREE" \
TASK9_SCOPE_BASE_COMMIT="$TASK9_SCOPE_BASE_COMMIT" TASK9_SCOPE_BASE_TREE="$TASK9_SCOPE_BASE_TREE" \
TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY'
import os
import sys
from pathlib import Path
repo = Path(os.environ["FULL0_REPO"])
sys.path.insert(0, str(repo / "docs/evidence"))
from stage_d_e4_clean_source_verifier import verify_evidence_package
result = verify_evidence_package(
    repo,
    freeze_commit=os.environ["TASK9_FREEZE_COMMIT"],
    freeze_tree=os.environ["TASK9_FREEZE_TREE"],
    scope_base_commit=os.environ["TASK9_SCOPE_BASE_COMMIT"],
    scope_base_tree=os.environ["TASK9_SCOPE_BASE_TREE"],
    reviewed_baseline_commit=os.environ["TASK8_8_REVIEWED_COMMIT"],
    reviewed_baseline_tree=os.environ["TASK8_8_REVIEWED_TREE"],
    binding_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json",
    manifest_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json",
    receipt_path=repo / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json",
    replay_receipt=False,
)
assert all(result.values())
print("Task8.8/Task9/Task10 detached recomputation PASS")
PY
TASK11_PUSHED_COMMIT="$TASK11_PUSHED_COMMIT" TASK11_PUSHED_TREE="$TASK11_PUSHED_TREE" \
TASK11_REVIEW_COMMIT="$TASK11_REVIEW_COMMIT" TASK11_REVIEW_TREE="$TASK11_REVIEW_TREE" \
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - <<'PY'
import os
from tools.ghb_phase1b import authority_deployment as deployment
task10 = deployment._validate_task10_evidence(
    pushed_tree_oid=os.environ["TASK11_PUSHED_TREE"]
)
review = deployment._validate_task11_review(
    task11_review_commit_oid=os.environ["TASK11_REVIEW_COMMIT"],
    task11_review_tree_oid=os.environ["TASK11_REVIEW_TREE"],
    pushed_commit_oid=os.environ["TASK11_PUSHED_COMMIT"],
    pushed_tree_oid=os.environ["TASK11_PUSHED_TREE"],
    task10=task10,
)
assert review["verdict"] == "PASS"
assert all(review[name] == 0 for name in (
    "authority_actions", "canary_actions", "host_actions",
    "model_actions", "provider_actions", "screen_actions",
))
print("Task11 exact child/provenance/action-zero validation PASS")
PY
```

Expected: the pushed source tree and exact-one review child relation are exact; global/Formal locks,
all side-effect spies and all external action counters except the already-recorded Task11 push remain closed/zero.

- [ ] **Step 3: Update root3 only and run all workflow/static validators**

Use `apply_patch` to record source gates complete, Task11 remote review complete, packet/Task12 next, and the full
objective still incomplete through Task15. Keep host/Authority/provider/model/Canary/Screen actions unperformed.

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-traceability.py \
  --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-review-authorization.py \
  --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-reviewer-assessment.py \
  --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 \
  starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json
PYTHONDONTWRITEBYTECODE=1 bash \
  starter-pack/scripts/verify-workflow-self-check.sh --root-state
PYTHONDONTWRITEBYTECODE=1 bash \
  starter-pack/scripts/verify-workflow-self-check.sh --all
wc -c task_plan.md findings.md progress.md
git diff --check
```

Expected: all exit `0`; strict traceability `17/17/17`; snapshot `complete` and phase truthful; each root file
`<36000`; full wrapper ends `Workflow source self-check passed`.

- [ ] **Step 4: Commit exact-three bookkeeping, review the handoff, then continue only through existing contracts**

```bash
git diff --name-only | sort > /tmp/source-handoff.actual
printf '%s\n' findings.md progress.md task_plan.md | sort \
  > /tmp/source-handoff.expected
diff -u /tmp/source-handoff.expected /tmp/source-handoff.actual
git diff --exit-code "$TASK11_REVIEW_COMMIT" -- \
  tools/ghb_phase1b docs/evidence docs/superpowers/evidence \
  docs/superpowers/scripts starter-pack experiments/generic-harness-benchmark
git add -- findings.md progress.md task_plan.md
git commit -m "docs(stage-d): hand off reviewed source to Task12"
test "$(git rev-parse HEAD^)" = "$TASK11_REVIEW_COMMIT"
test -z "$(git status --porcelain=v1 --untracked-files=no)"
```

One combined fresh readiness review must bind the full0 raw log/hash, security/compile/side-effect gates, pushed source
pair, Task10 evidence pair and Task11 review pair and return `0/0/0`. It authorizes only the next existing gate:
fresh out-of-tree fixed Task12 packet build/review, then the separately gated Task12 action using the existing user
authorization. It does not install the packet or perform Task12 itself.

After this task, do not invent a replacement Task12–15 plan. Continue in the existing authoritative order:

```text
existing Task12 packet build/review
→ existing Task12 exact pushed-host dual-ledger/v2 release
→ existing Task13 one Canary and reviewed handoff
→ existing Task14 risk/issuance authorization only
→ existing Task15 Screen40 independent review
→ mandatory STOP
```

Every existing external, security, data-integrity and sudo-deletion gate remains load-bearing. Local source refreeze
completion is only a prerequisite; the user's objective is complete only after the existing Task15 review and mandatory
STOP.

## Final self-review checklist

- [ ] The exact approved chain is restoration → Task8.8 → Task9 → Task10 → Task11 → fresh full0 → existing Task12–15.
- [ ] The restoration has exact 7 production + 9 tests + root3 = 19 paths, exact 11 assignments and exact 267-FQN hash.
- [ ] Task8.8 separates restoration raw source from its docs-only direct parent and changes exact nine hardening/artifact/root paths.
- [ ] All three selector implementations independently reject each one of four unchanged raw selectors.
- [ ] Task9 uses tests/generator RED, exact 11 final assignments, stage-before-build, fresh empty output,
  independent validation and exact-four `apply_patch` replacement in that order.
- [ ] Task9 changes exact 25 paths and makes no runtime/test/generator/artifact byte change after accepted replacement.
- [ ] Task10 evidence commit is the exact Task9 child; the review is a separate child and neither embeds its own identity.
- [ ] Task11 is exact non-force `origin`/`refs/heads/main`, and its review child is exact-one status `M` path.
- [ ] The final fresh gate is exact `871/skipped=2/exit0` with security, compile, side-effect and workflow gates.
- [ ] Root files remain `<36000` and traceability is `17/17/17` at every docs transition.
- [ ] No old artifact, historical blob/tree, cached candidate or ignored report is an input/seed/authority.
- [ ] Task12–15 remain authoritative and unchanged; the full user objective and mandatory STOP survive the local handoff.
