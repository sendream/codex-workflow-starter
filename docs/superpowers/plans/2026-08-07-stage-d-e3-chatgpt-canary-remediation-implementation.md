# Stage-D e3 ChatGPT Canary Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不调用 Provider 的前提下，用 TDD 实现 e3 的 ChatGPT 认证路由、失败 Egress Receipt v2 和闭合诊断透传，并产出一个可供后续 clean-checkout 证据阶段使用的 immutable implementation commit。

**Architecture:** 新增四个窄模块分别拥有 Auth Metadata、Auth Route、Egress Receipt 和 Diagnostic Envelope 的闭合语义；现有 materials/manifest/authorization/live-boundary/bridge/guard/canary 只消费这些模块，不各自复制规则。e1/e2 保留在 historical parse-only 路径，只有 e3 可进入 live admission；本计划执行范围止于本地/fake-upstream 零模型验证和 implementation commit。

**Tech Stack:** Python 3.12 标准库、`unittest`、canonical JSON + SHA-256、descriptor-relative/no-follow 文件访问、现有 Bubblewrap/fake-upstream 测试夹具、Git。

## Global Constraints

- Authority design: `docs/superpowers/specs/2026-08-07-stage-d-e3-chatgpt-canary-remediation-design.md` at design commit `6068e7ebc6402b98d071644a3026f57f436a4e81`.
- Generation must be exactly `ghb-stage-d-g10-gpt-5p6-sol-high-e3`; e1/e2 remain historical terminal and may never receive a new live authorization.
- Model/effort remain exactly `gpt-5.6-sol` / `high`; limits remain one attempt, one conservative model-call start, 120 seconds, no retry.
- Auth/route must be exactly `chatgpt -> chatgpt.com:443 -> SNI chatgpt.com`; no second Host, wildcard, fallback, TLS interception, or HTTP path-enforcement claim.
- `path_observation=/backend-api` is descriptive only and `path_enforced=false` is mandatory.
- Runtime may read bounded Home only through the safe metadata projection; no token/account/email bytes, lengths, values, raw stderr, Provider body, argv secrets, or credential material may enter errors, logs, snapshots, reports, or tests.
- Every started attempt must persist `egress/guard-receipt-v2.json` before Canary report/termination, including failure paths.
- Inner diagnostics use one canonical `stage-d-codex-bridge-v2:` envelope, maximum 4096 stderr bytes; malformed diagnostics fall back to closed outer classification.
- Candidate namespace remains without direct network; the Host Guard is the only route and all existing connection/byte/time/worker limits stay enforced.
- No new dependency, branch, worktree, database, OpenTelemetry runtime, Provider/API/model call, deployment, Authority refresh, Canary permit, Canary, Screen, Formal, M0, Attestation, or production action is in scope.
- Do not modify `experiments/generic-harness-benchmark/`; changes are limited to `tools/ghb_phase1b/`, its tests, this plan, and the root state files.
- Every task follows red → minimal green → focused regression → commit. A later task may not silently repair an earlier task without first adding a failing regression.
- Implementation execution requires a new explicit user authorization; this plan is not that authorization.

## File and ownership map

| File | Responsibility |
|---|---|
| `tools/ghb_phase1b/auth_metadata.py` | Safe bounded-Home `auth.json` parser and non-secret metadata digest |
| `tools/ghb_phase1b/auth_route.py` | Exact e3 auth/Host/SNI/path-observation contract and digest |
| `tools/ghb_phase1b/egress_receipt.py` | Receipt v2 schema, attempt binding, state derivation, file digest, atomic persistence |
| `tools/ghb_phase1b/diagnostic_envelope.py` | Bridge envelope v2, outer process fact, inner parsing, conflict registry, total outcome derivation |
| `generation_contract.py` | Current e3 identity and e1/e2 terminal set |
| `materials.py`, `manifest.py` | Non-authorizing material and runtime manifest propagation |
| `authorization.py`, `live_boundary.py` | Scope binding and live-admission equality checks |
| `codex_bridge.py`, `route_readiness.py` | Exact argv reconstruction and zero-model metadata/route readiness |
| `network_policy.py`, `egress_guard.py` | Exact ChatGPT policy/guard enforcement; no receipt business interpretation |
| `adapter.py`, `transport_canary.py` | Guard lifecycle, artifact persistence, outer facts, final report and termination integration |
| `tools/ghb_phase1b/tests/test_*.py` | Deterministic and fake-upstream contract/mutation coverage |

---

### Task 0: Make e3 the only live Generation

**Files:**
- Modify: `tools/ghb_phase1b/generation_contract.py`
- Modify: `tools/ghb_phase1b/tests/test_generation_contract.py`
- Modify: `tools/ghb_phase1b/tests/test_generation_termination.py`
- Modify: `tools/ghb_phase1b/tests/test_authorization_packet.py`

**Interfaces:**
- Produces: `LIVE_SOL_HIGH_GENERATION == "ghb-stage-d-g10-gpt-5p6-sol-high-e3"`.
- Produces: `TERMINAL_SOL_HIGH_GENERATIONS: frozenset[str]` containing e1 and e2.
- Preserves: `validate_generation_name(value: str) -> str` for historical parsing.
- Tightens: `validate_live_generation_name(value: str) -> str` to reject both e1 and e2.

- [ ] **Step 1: Write the failing Generation tests**

```python
def test_e3_is_the_only_live_sol_high_generation(self) -> None:
    self.assertEqual(LIVE_SOL_HIGH_GENERATION, "ghb-stage-d-g10-gpt-5p6-sol-high-e3")
    self.assertEqual(validate_live_generation_name(LIVE_SOL_HIGH_GENERATION), LIVE_SOL_HIGH_GENERATION)

def test_e1_and_e2_are_terminal_parse_only_generations(self) -> None:
    for generation in (
        "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
        "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
    ):
        self.assertEqual(validate_generation_name(generation), generation)
        with self.assertRaisesRegex(ValueError, "terminal"):
            validate_live_generation_name(generation)
```

- [ ] **Step 2: Run the focused tests and confirm RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_generation_contract \
  tools.ghb_phase1b.tests.test_generation_termination \
  tools.ghb_phase1b.tests.test_authorization_packet -v
```

Expected: FAIL because the live alias still points to e2 and e2 is not in an explicit terminal set.

- [ ] **Step 3: Implement the minimal e3/terminal constants**

```python
SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
SUCCESSOR_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
E3_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
TERMINAL_SOL_HIGH_GENERATIONS = frozenset(
    {SOL_HIGH_GENERATION, SUCCESSOR_SOL_HIGH_GENERATION}
)
LIVE_SOL_HIGH_GENERATION = E3_SOL_HIGH_GENERATION

def validate_live_generation_name(value: str) -> str:
    validate_generation_name(value)
    if value in TERMINAL_SOL_HIGH_GENERATIONS:
        raise ValueError("terminal Sol/high generation is revoked for new live calls")
    if value != LIVE_SOL_HIGH_GENERATION:
        raise ValueError("generation is not the active Sol/high generation")
    return value
```

- [ ] **Step 4: Re-run the focused tests and confirm GREEN**

Run the Step 2 command. Expected: PASS with no Provider/model call.

- [ ] **Step 5: Commit**

```bash
git add tools/ghb_phase1b/generation_contract.py \
  tools/ghb_phase1b/tests/test_generation_contract.py \
  tools/ghb_phase1b/tests/test_generation_termination.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py
git commit -m "fix(stage-d): make e3 the only live generation"
```

### Task 1: Add the secret-safe bounded-Home auth metadata parser

**Files:**
- Create: `tools/ghb_phase1b/auth_metadata.py`
- Create: `tools/ghb_phase1b/tests/test_auth_metadata.py`
- Modify: `tools/ghb_phase1b/codex_bridge.py`

**Interfaces:**
- Produces: `AUTH_METADATA_RECORD_TYPE`, `AUTH_CONTRACT_ID`, `AuthMetadataError`.
- Produces: `read_auth_metadata(codex_home: Path, *, provider_home_digest: str, codex_home_digest: str) -> dict[str, object]`.
- Produces: `auth_metadata_digest(value: Mapping[str, object]) -> str` over exactly `record_type/auth_contract_id/auth_mode`.
- Does not expose any token value, token length, account ID, email, or whole-home digest.

- [ ] **Step 1: Write failing parser and secret-safety tests**

Cover exact valid keys, duplicate top-level key, duplicate token key, symlink `auth.json`, non-regular file, `>1 MiB`, missing key, unknown key, `api_key`, `unavailable`, mixed API key + tokens, home digest mismatch, and a sentinel secret absent from `str(exception)` and serialized result.

```python
result = read_auth_metadata(
    home,
    provider_home_digest="sha256:" + "1" * 64,
    codex_home_digest="sha256:" + "1" * 64,
)
self.assertEqual(
    set(result),
    {"record_type", "auth_contract_id", "auth_mode", "auth_metadata_digest"},
)
self.assertNotIn("super-secret-access-token", json.dumps(result))
```

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_auth_metadata -v
```

Expected: import failure because `auth_metadata.py` does not exist.

- [ ] **Step 3: Implement descriptor-relative bounded parsing**

Use `os.open(codex_home, O_RDONLY|O_DIRECTORY|O_CLOEXEC)`, then
`os.open("auth.json", O_RDONLY|O_CLOEXEC|O_NOFOLLOW, dir_fd=home_fd)`. Require a regular single-link file, read at most `1_048_577` bytes, compare the same inode before/after, decode UTF-8, reject duplicate keys with `object_pairs_hook`, and return only:

```python
body = {
    "record_type": "stage_d_codex_auth_metadata_v1",
    "auth_contract_id": "codex-cli-0.146.0-chatgpt",
    "auth_mode": "chatgpt",
}
body["auth_metadata_digest"] = auth_metadata_digest(body)
```

All failures must raise one of a small fixed messages such as `"Codex auth metadata is invalid"`; never interpolate path contents or JSON values.

- [ ] **Step 4: Remove any competing auth-mode inference from `codex_bridge.py`**

Keep whole-home digest logic in `digest_codex_home()`, but do not make it an auth-mode parser. Import the new parser only where metadata is explicitly required.

- [ ] **Step 5: Run focused tests and secret scan**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_auth_metadata \
  tools.ghb_phase1b.tests.test_codex_bridge -v
rg -n "super-secret-access-token|refresh-secret-value" tools/ghb_phase1b --glob '!tests/**'
```

Expected: tests PASS; `rg` returns no production-code match.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/auth_metadata.py \
  tools/ghb_phase1b/codex_bridge.py \
  tools/ghb_phase1b/tests/test_auth_metadata.py
git commit -m "feat(stage-d): add bounded auth metadata projection"
```

### Task 2: Add the exact e3 Auth Route Contract

**Files:**
- Create: `tools/ghb_phase1b/auth_route.py`
- Create: `tools/ghb_phase1b/tests/test_auth_route.py`

**Interfaces:**
- Produces: `AuthRouteError`.
- Produces: `build_auth_route_contract(*, provider_id: str, endpoint_contract_digest: str, auth_metadata: Mapping[str, object], provider_home_digest: str) -> dict[str, object]`.
- Produces: `validate_auth_route_contract(value: Mapping[str, object]) -> dict[str, object]`.
- Produces: `auth_route_contract_digest(value: Mapping[str, object]) -> str`.
- Contract fields and constants match the design exactly; there is no default Host selection.

- [ ] **Step 1: Write failing exact-schema and mismatch tests**

Include valid e3, extra/missing field, wrong Generation/provider/auth mode/Host/port/SNI/path flag, wildcard/second Host, invalid digest, invalid `self_digest`, and `chatgpt + api.openai.com`.

```python
contract = build_auth_route_contract(
    provider_id="openai",
    endpoint_contract_digest="sha256:" + "1" * 64,
    auth_metadata=valid_auth_metadata(),
    provider_home_digest="sha256:" + "2" * 64,
)
self.assertEqual(contract["connect_host"], "chatgpt.com")
self.assertEqual(contract["path_enforced"], False)
self.assertEqual(validate_auth_route_contract(contract), contract)
```

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_auth_route -v
```

- [ ] **Step 3: Implement closed construction and validation**

Use one `_FIELDS` frozenset containing the 14 non-digest fields plus `self_digest`. Canonicalize with `sort_keys=True`, compact separators, `ensure_ascii=False`, `allow_nan=False`. `self_digest` is computed after removing itself. Require exact fixed values from the design and require `auth_metadata_digest` to match the validated metadata object.

- [ ] **Step 4: Run focused tests**

Run the Step 2 command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tools/ghb_phase1b/auth_route.py tools/ghb_phase1b/tests/test_auth_route.py
git commit -m "feat(stage-d): define e3 auth route contract"
```

### Task 3: Propagate Auth Route through materials and manifest

**Files:**
- Modify: `tools/ghb_phase1b/materials.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/config.example.json`
- Modify: `tools/ghb_phase1b/tests/test_materials.py`
- Modify: `tools/ghb_phase1b/tests/test_manifest.py`

**Interfaces:**
- Materials `contracts` becomes exactly `endpoint/configuration/resource/auth_route`.
- Configuration artifact gains `auth_route_contract_digest` and binds it to `contracts.auth_route.digest`.
- `build_stage_d_manifest(*, frozen: FrozenInputs, experiment_generation: str, model: str, model_digest: str, endpoint_digest: str, configuration_digest: str, provider_observation: Mapping[str, object], resource_contract_digest: str, reasoning_effort: str, outer_executable_digest: str, codex_binary_digest: str, codex_home_digest: str, auth_mode: str, auth_metadata_digest: str, provider_home_digest: str, auth_route_contract_digest: str, stage_d_source_digest: str, stage_d_prelive_review_digest: str, authority_deployment_contract_digest: str, authority_deployment_evidence_digest: str, trial_cap: int, model_digest_kind: str) -> dict[str, object]` gains the four auth-route arguments and keeps existing call-site values explicit.
- Manifest schema contains and validates those four fields; `provider_home_digest == codex_home_digest` is mandatory.

- [ ] **Step 1: Write failing material/manifest propagation tests**

Test missing fourth contract, mismatched configuration route digest, e2 route object, auth mode drift, metadata digest drift, Home digest inequality, and a valid e3 object.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_materials \
  tools.ghb_phase1b.tests.test_manifest -v
```

- [ ] **Step 3: Implement one-owner validation**

`materials.py` and `manifest.py` must call `validate_auth_route_contract()` rather than reproducing fixed Host/SNI rules. Compare the returned route fields to the Endpoint/configuration/runtime bindings and compare `auth_route_contract_digest` to the route `self_digest`.

- [ ] **Step 4: Update the example without secrets**

The example must contain a synthetic `auth_metadata_digest`, opaque `provider_home_digest`, and the exact e3 route contract. It must keep `credential_material="excluded"` and must not include token-shaped values.

- [ ] **Step 5: Run focused tests and the config secret guard**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_materials \
  tools.ghb_phase1b.tests.test_manifest \
  tools.ghb_phase1b.tests.test_credential_boundary -v
```

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/materials.py tools/ghb_phase1b/manifest.py \
  tools/ghb_phase1b/config.example.json \
  tools/ghb_phase1b/tests/test_materials.py \
  tools/ghb_phase1b/tests/test_manifest.py
git commit -m "feat(stage-d): bind auth route into materials and manifest"
```

### Task 4: Bind Auth Route into authorization and live admission

**Files:**
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Modify: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`

**Interfaces:**
- Authorization packet and `_SCOPE_FIELDS` gain `auth_mode`, `auth_metadata_digest`, `provider_home_digest`, `auth_route_contract_digest`.
- `validate_authorization_packet()` validates the route object referenced by packet/materials, not a Host string heuristic.
- `validate_live_boundary()` compares packet/manifest route fields and emits them into the immutable boundary.
- e1/e2 packet validation is available only through existing historical validation paths; live validation accepts only e3 types.

- [ ] **Step 1: Add failing scope and cross-layer drift tests**

Mutate each of the four new fields independently after recomputing unrelated digests. Add explicit tests that e2 evidence/nonce/receipt/Attestation cannot be supplied as an e3 predecessor and that moving the replay root cannot reopen e2.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions -v
```

- [ ] **Step 3: Implement scope and boundary propagation**

Add all four fields to the canonical scope preimage. Require `provider_home_digest == codex_home_digest`; rebuild the e3 route from packet fields; compare its digest with packet, manifest, and approved argv. Add no compatibility union to the live validator.

- [ ] **Step 4: Verify historical parse/live denial separation**

Add a fixture-based test that historical e2 report/termination validation still succeeds, followed by a live authorization call that rejects the same e2 Generation.

- [ ] **Step 5: Run focused tests**

Run the Step 2 command. Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/authorization.py tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/tests/test_authorization_packet.py \
  tools/ghb_phase1b/tests/test_live_boundary.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py
git commit -m "feat(stage-d): bind e3 route into live authorization"
```

### Task 5: Make Bridge argv reconstruct the full e3 route

**Files:**
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Modify: `tools/ghb_phase1b/tests/test_route_readiness.py`

**Interfaces:**
- Produces dataclass `LiveBridgeRuntime` with `codex_executable`, `codex_home`, `codex_binary_digest`, `codex_home_digest`, `timeout_seconds`, `model`, `reasoning_effort`, `experiment_generation`, `provider_id`, `endpoint_contract_digest`, `auth_mode`, `auth_metadata_digest`, `provider_home_digest`, `connect_host`, `connect_port`, `sni_host`, `path_observation`, `path_enforced`, `credential_material`, `auth_route_contract_digest`.
- `validate_live_bridge_argv(argv: Sequence[str], *, approved_executable: str, expected_entrypoint: Path, strict_route: bool = True) -> LiveBridgeRuntime` rejects duplicate, unknown, missing, defaulted, or historical fields.
- `run_codex_bridge(prompt: bytes, *, codex_executable: str, codex_home: Path, route_contract: Mapping[str, object], codex_script: Path | None = None, allow_test_seam: bool = False, codex_binary_digest: str | None = None, codex_home_digest: str | None = None, model: str, reasoning_effort: str, timeout_seconds: float) -> bytes` validates the reconstructed route before spawning Codex.

- [ ] **Step 1: Add failing argv table tests**

Use a table over every required flag from the design. For each row delete it, duplicate it, or change one value. Assert `BridgeError` occurs before the mocked `subprocess.Popen` is called. Add explicit short Generation, `path_enforced=true`, `api.openai.com`, extra flag, and old e2 argv cases.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_codex_bridge \
  tools.ghb_phase1b.tests.test_route_readiness -v
```

- [ ] **Step 3: Replace the expanding tuple with `LiveBridgeRuntime`**

Construct the dataclass only after exact flag cardinality/type validation. Rebuild `stage_d_auth_egress_route_contract_v1` from the parsed values and require its `self_digest` to equal `--auth-route-contract-digest`.

- [ ] **Step 4: Make CLI defaults impossible for live fields**

All e3 route flags use `required=True`; `--model`, `--reasoning-effort`, and `--timeout-seconds` also become required on the live CLI. Existing test seams construct their complete argv explicitly.

- [ ] **Step 5: Run focused tests**

Run the Step 2 command. Expected: PASS, with `Popen` call count zero in every invalid case.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/codex_bridge.py tools/ghb_phase1b/route_readiness.py \
  tools/ghb_phase1b/tests/test_codex_bridge.py \
  tools/ghb_phase1b/tests/test_route_readiness.py
git commit -m "feat(stage-d): reconstruct e3 route at the bridge"
```

### Task 6: Upgrade Network Policy and Host Guard to the ChatGPT route

**Files:**
- Modify: `tools/ghb_phase1b/network_policy.py`
- Modify: `tools/ghb_phase1b/egress_guard.py`
- Modify: `tools/ghb_phase1b/sandbox_runtime.py`
- Modify: `tools/ghb_phase1b/tests/test_egress_guard.py`
- Modify: `tools/ghb_phase1b/tests/test_egress_integration.py`
- Modify: `tools/ghb_phase1b/tests/test_workspace_snapshot.py`

**Interfaces:**
- Network policy constants become `stage_d_openai_network_policy_v2` / `stage-d-canary-chatgpt-endpoint-only-v2`.
- Guard constants become `stage_d_egress_guard_v2` / `stage-d-chatgpt-egress-guard-v2`.
- `network_policy_record(*, auth_route_contract: Mapping[str, object]) -> dict[str, object]` and guard construction require an explicit validated route.
- `HostEgressGuard(socket_path: Path, *, auth_route_contract: Mapping[str, object], connector: Callable[[str, int], socket.socket] | None = None)` has no live default Host; Task 7 later adds the attempt binding when Receipt v2 is introduced.

- [ ] **Step 1: Add failing exact route and bypass tests**

Test `CONNECT chatgpt.com:443` + matching SNI positive using fake upstream. Reject API Host, wildcard, second Host, wrong port/SNI, direct IPv4/IPv6, UDP, DNS, Unix-socket bypass, missing Guard, closing Guard, route digest drift, and old policy/guard identities.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_egress_guard \
  tools.ghb_phase1b.tests.test_egress_integration \
  tools.ghb_phase1b.tests.test_workspace_snapshot -v
```

- [ ] **Step 3: Implement explicit route consumption**

Generate Codex `-c` overrides from the validated `connect_host`; validate exact ordered overrides; set `_EXPECTED_TARGET` and SNI from the same route object. Keep all existing quotas unchanged. The Guard record must include `auth_route_contract_digest` and its own new identity.

- [ ] **Step 4: Keep namespace and proxy closure unchanged**

Verify `build_sandbox_argv()` still uses `--unshare-net`, loopback-only proxy, no inherited proxy environment, and the exact guard socket binding. Do not add an HTTP-path assertion.

- [ ] **Step 5: Run focused fake-upstream tests**

Run the Step 2 command. Expected: PASS; all tests remain zero-model.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/network_policy.py tools/ghb_phase1b/egress_guard.py \
  tools/ghb_phase1b/sandbox_runtime.py \
  tools/ghb_phase1b/tests/test_egress_guard.py \
  tools/ghb_phase1b/tests/test_egress_integration.py \
  tools/ghb_phase1b/tests/test_workspace_snapshot.py
git commit -m "feat(stage-d): enforce the e3 ChatGPT egress route"
```

### Task 7: Implement Receipt v2 schema and total state derivation

**Files:**
- Create: `tools/ghb_phase1b/egress_receipt.py`
- Create: `tools/ghb_phase1b/tests/test_egress_receipt_v2.py`
- Modify: `tools/ghb_phase1b/egress_guard.py`

**Interfaces:**
- Produces frozen `EgressAttemptBinding(experiment_generation, authorization_id, authorization_scope_digest, single_use_nonce_digest, boundary_digest, auth_route_contract_digest)`.
- Produces frozen `EgressReceiptValidation(status: str, self_digest: str, artifact_file_digest: str | None)`.
- Produces `validate_egress_receipt_v2(value, *, expected_binding, expected_policy_digest, expected_limits, artifact_bytes=None) -> EgressReceiptValidation`.
- Produces `derive_egress_receipt_status(counters: Mapping[str, int]) -> str` with the exact ordered seven-state design.
- Tightens `HostEgressGuard(socket_path: Path, *, auth_route_contract: Mapping[str, object], attempt_binding: EgressAttemptBinding, connector: Callable[[str, int], socket.socket] | None = None)` so every live Guard instance is attempt-bound.
- `HostEgressGuard.receipt()` emits v2 fields including a SHA-256 identifier derived from a fresh 128-bit random instance token.

- [ ] **Step 1: Write the complete state-table tests**

Create one valid fixture for each `positive`, `policy_denied`, `guard_rejected`, `upstream_failure`, `no_connection`, `mixed`, and `invalid`. Add mutations for counter conservation, active workers after close, limits drift, policy/route/Generation/authorization/nonce/boundary drift, forbidden `connections_accepted`, and invalid instance ID.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_egress_receipt_v2 -v
```

- [ ] **Step 3: Implement schema validation before state derivation**

First validate exact fields, SHA-256 formats, `state="closed"`, binding equality, limits, counter conservation, `self_digest`, and optional artifact bytes digest. Only then call `derive_egress_receipt_status()`. Any structural failure returns/raises invalid and may never be upgraded by counters.

- [ ] **Step 4: Implement the ordered status function exactly**

```python
def derive_egress_receipt_status(counters: Mapping[str, int]) -> str:
    negative = negative_categories(counters)
    positive_activity = has_positive_tunnel_or_bytes(counters)
    if len(negative) >= 2 or (positive_activity and negative):
        return "mixed"
    if negative == {"policy_denied"}:
        return "policy_denied"
    if negative == {"guard_rejected"}:
        return "guard_rejected"
    if negative == {"upstream_failure"}:
        return "upstream_failure"
    if strict_positive(counters):
        return "positive"
    if all_counter_activity_is_zero(counters):
        return "no_connection"
    return "invalid"
```

- [ ] **Step 5: Run focused tests**

Run the Step 2 command. Expected: PASS for every state and mutation.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/egress_receipt.py tools/ghb_phase1b/egress_guard.py \
  tools/ghb_phase1b/tests/test_egress_receipt_v2.py
git commit -m "feat(stage-d): add closed egress receipt v2"
```

### Task 8: Persist a Receipt for every started attempt

**Files:**
- Modify: `tools/ghb_phase1b/egress_receipt.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/tests/test_adapter.py`
- Modify: `tools/ghb_phase1b/tests/test_egress_receipt_v2.py`
- Modify: `tools/ghb_phase1b/tests/test_transport_canary.py`

**Interfaces:**
- `AgentRequest` gains `evidence_root: Path | None = None`; live e3 requests must supply the Canary root.
- `AgentRun` gains `stderr_overflow: bool = False`, `egress_receipt_path: Path | None = None`, and keeps the in-memory v1 field only for historical/test compatibility.
- Produces `persist_egress_receipt_v2(root: Path, receipt: Mapping[str, object]) -> tuple[Path, str]` returning exact path and full-file digest.
- Adapter `finish()` closes/snapshots the Guard and persists in `finally` before returning, on success and failure.

- [ ] **Step 1: Add failing persistence-order and filesystem tests**

Test success, provider nonzero exit, timeout, stderr overflow, candidate-output failure, Guard close failure, missing root, existing file, symlink destination, hardlink, non-regular file, short write, fsync failure, rename failure, parent fsync failure, and concurrent replacement. Patch the report/termination writers and assert receipt persistence is called first.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_adapter \
  tools.ghb_phase1b.tests.test_egress_receipt_v2 \
  tools.ghb_phase1b.tests.test_transport_canary -v
```

- [ ] **Step 3: Implement atomic no-follow persistence**

Create `egress/` mode `0700`; open the directory FD; create `guard-receipt-v2.<128-bit-hex>.tmp` with `O_EXCL|O_NOFOLLOW|O_CLOEXEC`, mode `0600`; write all canonical bytes; `fsync(file_fd)`; verify single-link regular inode; call `os.replace(temp_name, "guard-receipt-v2.json", src_dir_fd=directory_fd, dst_dir_fd=directory_fd)`; `fsync(directory_fd)`; reject a pre-existing final name.

- [ ] **Step 4: Fail closed when safe persistence is impossible**

If persistence fails, return an `AgentRun` with fixed `receipt_persistence_failed`, no secret/error interpolation, and no success. `run_transport_canary()` must still record Generation termination using the fixed code.

- [ ] **Step 5: Run focused tests**

Run the Step 2 command. Expected: PASS; every started fake attempt has one persisted v2 artifact or the fixed persistence failure.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/egress_receipt.py tools/ghb_phase1b/adapter.py \
  tools/ghb_phase1b/tests/test_adapter.py \
  tools/ghb_phase1b/tests/test_egress_receipt_v2.py \
  tools/ghb_phase1b/tests/test_transport_canary.py
git commit -m "feat(stage-d): persist egress evidence on every attempt"
```

### Task 9: Add Bridge failure envelope v2

**Files:**
- Create: `tools/ghb_phase1b/diagnostic_envelope.py`
- Create: `tools/ghb_phase1b/tests/test_diagnostic_envelope.py`
- Modify: `tools/ghb_phase1b/failure_taxonomy.py`
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Modify: `tools/ghb_phase1b/tests/test_failure_taxonomy.py`

**Interfaces:**
- `failure_taxonomy.py` exports one closed tuple registry and `validate_failure_tuple(stage: str, code: str, retryable: bool) -> None`.
- Produces `build_bridge_failure_envelope(evidence: FailureEvidence) -> dict[str, object]`.
- Produces `serialize_bridge_failure_envelope(envelope: Mapping[str, object]) -> bytes` with exact prefix/newline/EOF and `<=4096` bytes.
- Produces `parse_bridge_failure_stderr(raw: bytes) -> dict[str, object]` or a fixed `DiagnosticEnvelopeError(reason_code)`.

- [ ] **Step 1: Add failing envelope and mutation tests**

Cover exact canonical positive; bad prefix; leading/trailing bytes; missing newline; two JSON objects; duplicate key; extra/missing field; bool used as int; wrong bridge exit; invalid/null Codex return code; wrong byte count/raw digest/diagnostic digest; unknown stage/code; retryability mismatch; noncanonical JSON; truncation; 4097 bytes; embedded secret.

- [ ] **Step 2: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_diagnostic_envelope \
  tools.ghb_phase1b.tests.test_failure_taxonomy \
  tools.ghb_phase1b.tests.test_codex_bridge -v
```

- [ ] **Step 3: Implement one closed failure registry and envelope**

Build the envelope from bounded Codex stderr facts. `bridge_exit_code` is always integer `2`; `codex_process_return_code` is the child wait status or null; byte count/digest refer only to bounded Codex stderr. Recompute `diagnostic_digest` after removing itself.

- [ ] **Step 4: Emit only the v2 wire format from Bridge main**

`codex_bridge.main()` writes the exact serialized envelope directly to `sys.stderr.buffer` and returns `2`. It must not wrap it in the old `stage-d-codex-bridge:` text or include `str(error)`.

- [ ] **Step 5: Run focused tests and secret scan**

Run the Step 2 command, then:

```bash
rg -n "stage-d-codex-bridge:" tools/ghb_phase1b --glob '!tests/**'
```

Expected: no old-prefix production match.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/diagnostic_envelope.py \
  tools/ghb_phase1b/failure_taxonomy.py tools/ghb_phase1b/codex_bridge.py \
  tools/ghb_phase1b/tests/test_diagnostic_envelope.py \
  tools/ghb_phase1b/tests/test_failure_taxonomy.py \
  tools/ghb_phase1b/tests/test_codex_bridge.py
git commit -m "feat(stage-d): add closed bridge diagnostic envelope"
```

### Task 10: Derive the Canary result from outer fact, inner diagnostic, and Receipt

**Files:**
- Modify: `tools/ghb_phase1b/diagnostic_envelope.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: `tools/ghb_phase1b/tests/test_diagnostic_envelope.py`
- Modify: `tools/ghb_phase1b/tests/test_transport_canary.py`

**Interfaces:**
- Produces `build_outer_process_fact(*, return_code: int | None, timed_out: bool, overflow: bool, stderr: bytes) -> dict[str, object]`.
- Produces `derive_inner_diagnostic(outer_stderr: bytes) -> dict[str, object]` with exact `accepted/rejected/absent` shape.
- Produces `derive_evidence_conflict(*, outer_process_fact, inner_diagnostic, receipt_status) -> dict[str, object]`.
- Produces `derive_canary_outcome(*, outer_process_fact, inner_diagnostic, receipt_status) -> dict[str, object]` with exactly one of `evidence_conflict/receipt_failure/accepted_inner/outer_fallback/success`.
- e3 report record type becomes `stage-d-transport-canary-v2`; historical v1 validator remains parse-only.

- [ ] **Step 1: Add an exhaustive evidence-tuple table**

Generate the Cartesian product of outer return `{0,2,None}`, timeout `{false,true}`, overflow `{false,true}`, inner `{absent,accepted,rejected}`, and receipt `{positive,policy_denied,guard_rejected,upstream_failure,no_connection,mixed,invalid,missing}`. Assert every tuple produces exactly one derivation and that any unclassified tuple becomes `evidence_conflict/unclassified_evidence_tuple`.

- [ ] **Step 2: Add targeted precedence tests**

Lock the design precedence: conflict before receipt, receipt before accepted inner, accepted inner before outer fallback, and success only for `(rc=0, no timeout, no overflow, inner absent, receipt positive)`. Verify reason arrays are sorted unique strings.

- [ ] **Step 3: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_diagnostic_envelope \
  tools.ghb_phase1b.tests.test_transport_canary -v
```

- [ ] **Step 4: Persist and bind `outer-stderr.bin`**

Write the adapter’s bounded stderr bytes atomically under the Canary root. `stderr_byte_count == len(file_bytes)` and `stderr_digest == sha256(file_bytes)`; overflow means the file contains only the retained bound and `overflow=true`. Empty stderr uses the standard empty SHA-256.

- [ ] **Step 5: Replace string reclassification in e3 report construction**

For e3, never call `_text()` on Bridge stderr. Build the three exact objects, read/validate Receipt v2 from disk, call the total derivation, and copy only the selected closed stage/code/retryable. Keep `model_call_count = int(run.invocation_started)` as a conservative start fact.

- [ ] **Step 6: Validate v2 report and historical v1 separately**

The live report validator accepts only v2/e3; historical v1/e1/e2 artifacts use a named historical parser. A successful v2 report has null failure fields; every failed report has a non-null derivation and termination digest.

- [ ] **Step 7: Run focused tests**

Run the Step 3 command. Expected: PASS for the full tuple table and historical fixtures.

- [ ] **Step 8: Commit**

```bash
git add tools/ghb_phase1b/diagnostic_envelope.py tools/ghb_phase1b/adapter.py \
  tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/tests/test_diagnostic_envelope.py \
  tools/ghb_phase1b/tests/test_transport_canary.py
git commit -m "feat(stage-d): derive e3 canary evidence fail closed"
```

### Task 11: Close zero-model readiness and cross-layer mutation coverage

**Files:**
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/g10_wiring.py`
- Modify: `tools/ghb_phase1b/tests/test_route_readiness.py`
- Modify: `tools/ghb_phase1b/tests/test_readiness_manifest.py`
- Modify: `tools/ghb_phase1b/tests/test_g10_wiring.py`
- Modify: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`

**Interfaces:**
- Readiness re-reads bounded Home, recomputes auth metadata and route contract, and records `model_call_count=0`.
- Readiness checks include `auth_metadata`, `auth_route`, `auth_route_cross_layer`, `network_policy_v2`, `egress_guard_v2`, and existing sandbox/credential checks.
- Runtime admission rejects any single-layer digest mutation before an adapter/model process starts.

- [ ] **Step 1: Add failing readiness and mutation tests**

Create table-driven mutations across materials, manifest, authorization, boundary, approved argv, Bridge-rebuilt route, Network Policy, Guard record, Receipt, and bounded Home auth mode. Assert each produces one stable failure code and mocked adapter/Provider call count zero.

- [ ] **Step 2: Add Credential and path-claim regressions**

Assert candidate argv/environment/materials/report contain no credential bytes; `path_enforced=true` is rejected; `/backend-api` is retained only as observation; a second required Host fails readiness and requires a new Generation.

- [ ] **Step 3: Run and confirm RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_route_readiness \
  tools.ghb_phase1b.tests.test_readiness_manifest \
  tools.ghb_phase1b.tests.test_g10_wiring \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions -v
```

- [ ] **Step 4: Implement readiness recomputation using shared modules**

Do not copy Host/SNI/schema rules into `route_readiness.py`; call `read_auth_metadata()`, `validate_auth_route_contract()`, `validate_network_policy_record()`, and `validate_egress_guard_record()`. Preserve zero model calls and non-authorizing status.

- [ ] **Step 5: Run focused Stage-D discovery**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' -v
```

Expected: all executed tests PASS; only already-documented environment skip(s) are allowed; no Provider/model call.

- [ ] **Step 6: Commit**

```bash
git add tools/ghb_phase1b/route_readiness.py tools/ghb_phase1b/readiness_manifest.py \
  tools/ghb_phase1b/g10_wiring.py \
  tools/ghb_phase1b/tests/test_route_readiness.py \
  tools/ghb_phase1b/tests/test_readiness_manifest.py \
  tools/ghb_phase1b/tests/test_g10_wiring.py \
  tools/ghb_phase1b/tests/test_stage_d_security_regressions.py
git commit -m "test(stage-d): close e3 zero-model route mutations"
```

### Task 12: Produce the immutable implementation commit and stop

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Verify only: `experiments/generic-harness-benchmark/`

**Interfaces:**
- Produces one clean implementation HEAD containing runtime, tests, and accurate root state.
- Does not produce source digest, Test Receipt, materials, readiness artifact, evidence/docs commit, deployment package, Authority operation, authorization, or live call; those belong to separately authorized later stages.

- [ ] **Step 1: Run syntax and focused Stage-D verification**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q tools/ghb_phase1b
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s tools/ghb_phase1b/tests -p 'test_*.py' -v
```

- [ ] **Step 2: Run repository validation**

```bash
python3 starter-pack/project/.agents/scripts/validate-traceability.py \
  --root . --task-plan task_plan.md --progress progress.md \
  --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --format text
bash starter-pack/scripts/verify-workflow-self-check.sh
```

- [ ] **Step 3: Prove the G10/R21 baseline was not modified**

```bash
git diff --exit-code 93f9997 -- experiments/generic-harness-benchmark
```

Expected: exit 0 and no output.

- [ ] **Step 4: Update root state with only local implementation facts**

Record exact test totals, skip reasons, implementation scope, no Provider/model call, no deployment, no M0/Attestation, and the next gate: create an immutable implementation commit and request a separate clean-checkout evidence authorization. Do not write future digests or PASS claims.

- [ ] **Step 5: Check the complete diff**

```bash
git diff --check
git status --short
git diff --stat 93f9997
git diff 93f9997 -- tools/ghb_phase1b task_plan.md findings.md progress.md
```

- [ ] **Step 6: Commit the final root-state reconciliation**

```bash
git add task_plan.md findings.md progress.md
git commit -m "docs(stage-d): close e3 local implementation"
```

- [ ] **Step 7: Verify immutable implementation HEAD and stop**

```bash
git status --short
git rev-parse HEAD
git diff --exit-code HEAD -- tools/ghb_phase1b
```

Expected: clean worktree; one exact implementation HEAD. Stop here. Do not calculate or commit future clean-checkout evidence, do not push, deploy, refresh Authority, issue a permit, or call the Provider.

## Design coverage

| Design requirement | Implementing task(s) | Verification owner |
|---|---|---|
| e3 only live; e1/e2 terminal parse-only | 0, 4 | Generation and authorization tests |
| Safe ChatGPT auth metadata projection | 1, 11 | Auth metadata and readiness tests |
| Exact Auth Route contract and path-claim limit | 2, 5, 11 | Route/Bridge/security mutation tests |
| Materials/manifest/authorization/live-boundary propagation | 3, 4 | Cross-layer digest mutation tests |
| Exact Bridge argv reconstruction | 5 | Bridge pre-spawn table tests |
| ChatGPT Network Policy/Guard with no bypass | 6 | Fake-upstream and namespace integration tests |
| Receipt v2 schema and mutually exclusive status | 7 | Exhaustive receipt state table |
| Receipt persisted on success and failure before report | 8 | Adapter filesystem/order tests |
| Canonical inner diagnostic envelope | 9 | Envelope mutation tests |
| Outer/inner/receipt total derivation | 10 | Cartesian evidence-tuple tests |
| Zero-model end-to-end readiness and secret safety | 11 | Full Stage-D discovery |
| Compile, repo self-check, unchanged G10/R21, immutable stop | 12 | Local closeout commands |
| Clean-checkout evidence commit, reviewer, deploy, Authority and live phases | Not in this plan | Must receive later independent plans/authorizations |

Coverage gaps found during self-review: none inside the authorized implementation-plan scope. The publication and external-system stages are intentionally excluded, not omitted.

## Plan self-review checklist

- [ ] Every design acceptance item maps to at least one Task 0–11 failing test.
- [ ] e1/e2 remain parseable but cannot enter live admission.
- [ ] Auth Metadata, Auth Route, Receipt, and Diagnostic each have one authoritative module.
- [ ] Every cross-layer route field is reconstructed, not trusted from a producer `status`.
- [ ] Every started attempt has a closed Receipt v2 or a fixed persistence failure.
- [ ] Every outer/inner/receipt tuple has one deterministic result.
- [ ] Focused tests, full Stage-D discovery, compileall, traceability, migration, self-check, and unchanged G10/R21 baseline are all required.
- [ ] No task contains Provider/model calls, deployment, Authority refresh, authorization issuance, Canary, Screen, Formal, M0, Attestation, push, or production actions.

## Execution handoff

Plan execution is not authorized by this document. After a separate explicit user authorization, use one of:

1. **Subagent-Driven (recommended):** use `superpowers:subagent-driven-development`; one fresh implementer per task, followed by specification and code-quality review before moving on.
2. **Inline Execution:** use `superpowers:executing-plans`; execute in bounded batches with review checkpoints.

Both options must stop after Task 12’s immutable implementation commit. Clean-checkout evidence generation and every external-system phase require later, separate authorization.
