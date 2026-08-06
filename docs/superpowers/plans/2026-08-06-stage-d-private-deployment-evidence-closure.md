# Stage-D Private Deployment Evidence Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为精确 `bd619065577d2d4d5c6d6fb2b0d54161f9146d50` Stage-D 部署生成一个 source-bound、零模型、root-owned、可由独立 reviewer 重算的私有状态证据包，关闭 UID `997:988` 私有目录不可移交审核的缺口，同时保持 Canary、Screen、Formal、M0、Attestation 和生产全部阻塞。

**Architecture:** 一次性 root runner 与 UID 997 verifier 都位于 `tools/ghb_phase1b/` Runtime 闭包之外。独立 reviewer 先冻结两份 source digest；root runner 只创建全新证据目录、以 inherited FD 执行已审核 verifier、建立无外部路由的 network namespace、降权并封装原始工件；verifier 只从公开 Deployment Record 派生私有目标，以 descriptor-relative 方法检查部署 Source、bounded Provider Home、Termination/Replay/Canary 路径和 Completion Authority closed projection。实现完成、独立源码预审、root 主机执行、独立执行后复核是四道独立硬门。

**Tech Stack:** Python 3.12 标准库、`unittest`、Linux `/proc`、`openat`/`O_NOFOLLOW`、`unshare`、`setpriv`、AF_UNIX、Git、canonical JSON、SHA-256。

## Global Constraints

- 影响范围仅为 `docs/evidence/` 下的一次性审核工具、实施计划和根状态；不修改 base、full、global starter pack。
- 不修改 `tools/ghb_phase1b/`、其测试树或冻结 Test Receipt；任何相关 diff 都使本计划失效并要求重新部署。
- 所有实现先写失败测试，再做最小实现；测试不得读取真实 Provider Home、不得连接 Completion Authority、不得启动 Codex、Adapter、Bridge、Egress Guard 或 Provider client。
- 不创建分支、worktree 或新依赖；只使用 Python 标准库和本机已有绝对路径工具。
- 不打印、解析、复制或提交 `auth.json` 内容；只允许由 UID 997 verifier 为摘要读取 bytes，并输出文件名、大小、stat 和 digest。
- root/operator 在本阶段属于信任边界；本计划不声称抵抗恶意 root。
- 独立源码预审 PASS 前不得执行 root runner；执行后独立复核 PASS 前不得把 F74 标为 closed。
- 本计划不授权 Canary 或 Provider 调用，不生成 Permit/Replay/Receipt/Attestation，不建立 M0，也不进入 Screen、Formal 或生产。
- 失败必须输出闭合错误码和非机密诊断；不得以自然语言 `pass`、runner 自报摘要或 operator 自报结论替代原始事实。

---

### Task 0: Freeze the implementation boundary and TDD loader

**Files:**
- Create: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Runtime commit: `bd619065577d2d4d5c6d6fb2b0d54161f9146d50`
- Stage-D source digest: `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`
- Deployment record digest: `sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8`
- Binding set digest: `sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f`
- Exact argv digest: `sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e`

- [ ] **Step 1: Add an import-by-path test harness.** Because the reviewed files contain hyphens, load them without changing the approved filenames:

```python
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def load_module(name: str, path: Path):
    spec = spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {path}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
```

- [ ] **Step 2: Write the first RED tests.** Load only the not-yet-created verifier and assert the first canonical primitive contract:

```python
self.assertEqual(
    verifier.canonical_json_bytes({"z": 1, "a": "中"}),
    b'{"a":"\xe4\xb8\xad","z":1}',
)
```

- [ ] **Step 3: Run RED deliberately.** Run:

```bash
python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -v
```

Expected: import/file-not-found failure because runner and verifier do not yet exist.

- [ ] **Step 4: Record the execution boundary in root state.** Change the active state to `implementation-planned / local-tdd-not-started / e2-canary-blocked`; state explicitly that source review and root execution are separate future gates.

- [ ] **Step 5: Do not commit a permanently RED tree.** Keep the RED output as execution evidence, proceed directly to Task 1, and include the harness plus minimal implementation in Task 1's GREEN commit.

---

### Task 1: Implement canonical primitives and closed input parsing

**Files:**
- Create: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `canonical_json_bytes(value: object) -> bytes`
- `sha256_digest(data: bytes) -> str`
- `read_exact_json_fd(fd: int, *, maximum_bytes: int) -> dict[str, object]`
- `parse_input_binding(value: object) -> InputBinding`
- `parse_deployment_record(value: object) -> DeploymentRecord`

- [ ] **Step 1: Add RED tests for canonical JSON and bounded FD input.** Cover sorted keys, UTF-8, duplicate/trailing JSON rejection, non-object rejection, short/oversized reads and unknown top-level fields.

```python
self.assertEqual(
    verifier.canonical_json_bytes({"z": 1, "a": "中"}),
    b'{"a":"\xe4\xb8\xad","z":1}',
)
with self.assertRaisesRegex(verifier.VerificationError, "input-too-large"):
    verifier.read_exact_json_fd(read_fd, maximum_bytes=8)
```

- [ ] **Step 2: Add RED tests for the closed binding schema.** The binding must contain only:

```text
record_type
run_id
started_at_utc
review_record_digest
runner_digest
verifier_digest
deployment_record_digest
deployment_record_path
source_root
runtime_commit
source_digest
binding_set_digest
exact_argv_digest
parent_netns_inode
expected_uid
expected_gid
expected_environment
```

Reject an extra path, a relative path, a non-UTC timestamp, malformed SHA-256, UID/GID drift and any mismatched fixed digest.

- [ ] **Step 3: Implement the minimal parser.** Use frozen dataclasses and explicit field-set equality; never use permissive `.get()` defaults for trust-bearing fields.

```python
@dataclass(frozen=True)
class InputBinding:
    run_id: str
    started_at_utc: str
    review_record_digest: str
    runner_digest: str
    verifier_digest: str
    deployment_record_path: Path
    source_root: Path
    parent_netns_inode: int
    expected_uid: int
    expected_gid: int
    expected_environment: tuple[tuple[str, str], ...]
```

- [ ] **Step 4: Implement the closed Deployment Record parser.** Require `record_type=stage-d-e2-live-client-runtime-deployment-v1`, `status=prepared-not-authorized`, the exact fixed digests, UID/GID/groups, source path, Provider Home, state roots, absent future targets and blocked gate state. Do not accept operator-supplied private target paths outside this record.

- [ ] **Step 5: Run focused tests GREEN.** Run the test file; canonical/parser tests pass while later unimplemented test classes remain skipped only through explicit `@unittest.skipUnless(hasattr(...))` guards. Remove each guard in the task that implements it.

- [ ] **Step 6: Commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): add closed private evidence inputs"
```

---

### Task 2: Verify the process, privilege, environment and network boundary

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `read_proc_status(text: str) -> ProcessStatus`
- `verify_process_contract(*, status_text: str, groups: list[int], cwd: Path, umask: int, environment: Mapping[str, str], expected: InputBinding) -> dict[str, object]`
- `install_socket_audit_hook() -> None`
- `read_network_namespace_facts(proc_root: Path = Path('/proc')) -> dict[str, object]`

- [ ] **Step 1: Write table-driven RED tests for all identity leaves.** Independently mutate real/effective/saved/filesystem UID and GID, `Groups`, each of `CapInh/CapPrm/CapEff/CapBnd/CapAmb`, `NoNewPrivs`, cwd, umask and every environment key. Each mutation must reach a distinct closed rejection code.

```python
for field in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
    mutated = valid_status.replace(f"{field}:\t0000000000000000", f"{field}:\t0000000000000001")
    with self.subTest(field=field), self.assertRaisesRegex(verifier.VerificationError, f"{field.lower()}-not-zero"):
        verifier.verify_process_contract(status_text=mutated, **valid_kwargs)
```

- [ ] **Step 2: Write RED tests for network isolation.** Provide fake `/proc` fixtures and require:

```text
child netns inode != parent netns inode
interfaces == {lo}
IPv4 external routes == []
IPv6 external routes == []
```

Reject a default route, an `eth0` interface and reuse of the parent namespace inode.

- [ ] **Step 3: Write RED tests for the Python audit hook.** In a subprocess, AF_UNIX socket creation is allowed; AF_INET and AF_INET6 creation must terminate with `network-family-forbidden` before connect.

- [ ] **Step 4: Implement process parsing and verification.** Read `/proc/self/status`, `os.getgroups()`, `os.getcwd()`, a non-destructive umask probe and exact `os.environ`. Require:

```text
Uid = 997 997 997 997
Gid = 988 988 988 988
Groups = []
NoNewPrivs = 1
all five capability sets = 0
cwd = /
umask = 077
```

- [ ] **Step 5: Implement the audit hook before any Authority import.** Only `socket.AF_UNIX` and non-network socket families explicitly needed by the interpreter may pass; AF_INET/AF_INET6 always raise `VerificationError`.

- [ ] **Step 6: Run focused tests GREEN and commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): verify private evidence process boundary"
```

---

### Task 3: Implement descriptor-relative private path verification

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `open_absolute_directory_nofollow(path: Path) -> int`
- `scan_regular_file_at(parent_fd: int, name: str) -> FileFact`
- `scan_directory_twice(path: Path, *, expected_uid: int, expected_gid: int, expected_mode: int) -> DirectoryScan`
- `verify_absent_target(parent: Path, target_name: str, *, expected_uid: int, expected_gid: int, expected_mode: int) -> dict[str, object]`

- [ ] **Step 1: Write RED tests for path attacks.** Cover a symlink at every parent level, a symlink leaf, hardlink (`st_nlink != 1`), FIFO/socket/device, parent rename/swap, changed inode between scan/open, changed bytes between hash/stat, unexpected file, permissive mode, wrong owner and absent required parent.

```python
with self.assertRaisesRegex(verifier.VerificationError, "symlink-forbidden"):
    verifier.scan_directory_twice(symlinked_home, expected_uid=os.getuid(), expected_gid=os.getgid(), expected_mode=0o700)
```

- [ ] **Step 2: Implement absolute traversal from a held root FD.** Split the absolute path into literal components; for each component call `os.open(..., O_DIRECTORY | O_NOFOLLOW, dir_fd=current_fd)`, immediately `fstat`, and never re-open a previously checked component by absolute path.

- [ ] **Step 3: Implement stable file scanning.** For each allowed file:

```text
openat(parent_fd, name, O_RDONLY|O_CLOEXEC|O_NOFOLLOW)
fstat before
stream SHA-256 with a fixed maximum
fstat after
require identical dev/inode/mode/uid/gid/nlink/size/mtime_ns
```

Do not decode or parse the bytes.

- [ ] **Step 4: Implement a double directory scan.** Enumerate the directory from its held FD before and after the deployed shape validator. Require an identical sorted entry set, identical per-file facts and identical canonical digest.

- [ ] **Step 5: Implement exact absent-target verification.** Open only the record-derived parent FD and use no-follow `stat`/`lstat` semantics for the exact basename. Do not infer global absence or absence of other generations.

- [ ] **Step 6: Run all descriptor tests GREEN.** Repeat the rename/symlink mutations in a short loop to make TOCTOU regressions deterministic; tests must fail closed rather than flake.

- [ ] **Step 7: Commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): add descriptor-safe private state scans"
```

---

### Task 4: Verify deployed source, Provider Home and Completion Authority

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `verify_deployed_source(record: DeploymentRecord) -> dict[str, object]`
- `verify_provider_home(record: DeploymentRecord) -> dict[str, object]`
- `verify_authority(record: DeploymentRecord) -> dict[str, object]`
- `closed_authority_projection(value: object) -> dict[str, object]`

- [ ] **Step 1: Add RED source tests.** Use a real temporary Git repository to reject wrong HEAD, dirty files, remotes, source digest drift, symlink root and a source path different from the record. All Git calls must use absolute `/usr/bin/git` and command-local `-c safe.directory=<resolved-source>`.

- [ ] **Step 2: Add RED Provider Home tests.** Use a fake deployed `validate_provider_home_shape()` seam plus real descriptor scans. Require exactly one `auth.json`, owner `997:988`, home mode `0700`, file mode `0600`, link count 1, expected bytes/size/digest and a stable second scan. Assert output contains no byte prefix, parsed JSON key, token, account or authentication status.

- [ ] **Step 3: Add RED Authority tests.** Inject a fake `probe_details()` callable. Accept only the closed projection:

```text
record_type/status
authority identity
algorithm/key id
ledger head
ready
append-only
client UID/GID/groups
provider_calls == 0 only as an Authority probe leaf
```

Reject missing/extra fields, wrong Authority root, non-AF_UNIX use, stale ledger head shape, `ready=false` and natural-language summaries.

- [ ] **Step 4: Implement deployed imports only after the process/network gate.** Insert the exact deployed source root in `sys.path` only after source path binding is validated, then import only:

```python
from tools.ghb_phase1b.codex_bridge import validate_provider_home_shape
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.generation_termination import authority_root, get_completion_authority
```

No Adapter, Bridge, Canary, Permit, Coordinator or authorization issuer import is allowed.

- [ ] **Step 5: Implement the closed output facts.** Provider Home output must say:

```json
{
  "credential_file_hashed": true,
  "credential_semantics_inspected": false,
  "credential_content_emitted": false
}
```

Authority output contains only its closed projection and canonical digest, never socket response bytes outside that projection.

- [ ] **Step 6: Run focused tests GREEN and commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): verify deployed private runtime state"
```

---

### Task 5: Assemble the verifier result without circular claims

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `verify_private_deployment(binding: InputBinding, record: DeploymentRecord, *, dependencies: VerificationDependencies) -> dict[str, object]`
- `main(argv: Sequence[str] | None = None) -> int`

- [ ] **Step 1: Add RED end-to-end verifier tests.** Build a complete temporary private-state fixture and assert one canonical JSON line on success. Independently flip every leaf and assert nonzero exit with one closed error code on stderr and no success record.

- [ ] **Step 2: Add claim-boundary tests.** Assert the output contains only narrow facts:

```text
provider_invocation_by_verifier = not-invoked
canary_invocation_by_verifier = not-invoked
replay_target = absent
canary_target = absent
deployment_record_canary_status = blocked
```

Reject output schemas containing `provider_calls=0`, `canary_executed=false`, `canary_authorized=false`, `m0=true`, `attestation=true` or `phase1b=true`.

- [ ] **Step 3: Add provenance tests.** Each check result must carry a fixed `source_kind` and `source_digest`; no top-level `status=pass` may be accepted as an input leaf. The final status is derived only when every fixed check returns its typed pass value.

- [ ] **Step 4: Implement deterministic orchestration.** Run gates in this order:

```text
input/deployment digest
process/privilege/environment
network namespace
runner/verifier binding
deployed source
Provider Home
termination root
Authority probe
replay target
Canary target
claim boundary
```

- [ ] **Step 5: Implement CLI FD-only input.** Accept `--binding-fd` and `--deployment-record-fd`; reject path alternatives and inherited unexpected descriptors. Emit canonical JSON to stdout, bounded one-line failure JSON to stderr, and return `0` only for the complete pass record.

- [ ] **Step 6: Run verifier tests GREEN and commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): derive private deployment verification"
```

---

### Task 6: Implement the immutable root runner and evidence bundle

**Files:**
- Create: `docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py`
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- `build_child_argv(*, verifier_fd: int, binding_fd: int, deployment_record_fd: int) -> tuple[str, ...]`
- `create_run_directory(parent: Path, *, deployment_record_digest: str, run_id: str) -> Path`
- `run_reviewed_verifier(config: RunnerConfig, *, executor: Executor = subprocess.run) -> Path`
- `main(argv: Sequence[str] | None = None) -> int`

- [ ] **Step 1: Write RED argv tests.** Require this exact executable chain and no alternatives:

```text
/usr/bin/unshare --net --
/usr/bin/setpriv --reuid=997 --regid=988 --clear-groups
  --no-new-privs --inh-caps=-all --ambient-caps=-all --bounding-set=-all
/usr/bin/env -i
  PYTHONDONTWRITEBYTECODE=1
  PYTHONPATH=/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50
  LC_ALL=C.UTF-8
/usr/bin/python3.12 /proc/self/fd/<verifier-fd>
  --binding-fd <binding-fd>
  --deployment-record-fd <deployment-record-fd>
```

The test must reject extra environment variables, inherited credentials, a path-based verifier, a different source root, missing capability drop or supplementary groups.

- [ ] **Step 2: Write RED fresh-directory tests.** Require root-owned parent and `mkdir` fail-if-exists. Reject symlink parents, wrong owner/mode, an existing run ID, pre-existing artifact name and a deployment digest directory not equal to the actual file digest.

- [ ] **Step 3: Write RED reviewed-source tests.** Open runner and verifier with `O_NOFOLLOW`, compare their exact file digests with an independent source-review record, then test replacement, truncation, chmod, chown and mtime changes between pre/post `fstat` and hash.

- [ ] **Step 4: Write RED evidence-bundle tests.** A fake executor must prove that the runner persists, without interpretation:

```text
runner.py
runner.sha256
verifier.py
verifier.sha256
source-review.json
input-binding.json
execution-record.json
stdout.json
stderr.txt
exit-code.txt
deployment-record.json
SHA256SUMS
```

Require `SHA256SUMS` to cover every file except itself and require the runner to print its SHA256SUMS file digest separately.

- [ ] **Step 5: Implement the minimal root runner.** It must:

```text
validate root execution and source-review PASS
create a unique run_id and UTC timestamp
open reviewed sources/record once with O_NOFOLLOW
create stdout/stderr/binding FDs before dropping privilege
record parent netns inode
launch exact argv with close_fds=true and only explicit pass_fds
wait for exit
re-hash/re-fstat the same source FDs
persist raw exit facts
chmod files 0444 and directories 0555
```

It must never traverse Provider Home, call Authority or rewrite verifier status.

- [ ] **Step 6: Preserve the verifier exit truthfully.** A nonzero verifier exit still produces an immutable evidence bundle but the runner itself returns nonzero; no artifact field may relabel it as pass.

- [ ] **Step 7: Run runner tests GREEN and commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "feat(stage-d): package immutable private deployment evidence"
```

---

### Task 7: Complete the adversarial matrix and local zero-model verification

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

- [ ] **Step 1: Add the full negative matrix.** Every row must demonstrate the actual reject path, not just a changed digest:

```text
wrong real/effective/saved/filesystem UID or GID
non-empty supplementary groups
any non-zero capability set or NoNewPrivs=0
cwd/umask/environment drift
parent/child network namespace reuse or external route
AF_INET/AF_INET6 socket creation
runner/verifier source replacement or digest drift
existing run directory/artifact overwrite attempt
Deployment Record field/digest/path drift
Source HEAD/dirty/remote/source-digest drift
Provider Home symlink/hardlink/special-file/rename/content drift
Termination/Replay/Canary owner/mode/path drift
Authority extra/missing/unready/stale projection
replay or Canary exact target exists
credential bytes appear in stdout/stderr
global Provider/Canary/M0/Attestation claim appears
```

- [ ] **Step 2: Add runner/verifier disagreement cases.** Fake a verifier success with nonzero exit, a verifier failure with zero exit, malformed stdout, multiple JSON lines, non-empty stderr on success and a mutated post-run FD. All must fail closed.

- [ ] **Step 3: Run the focused suite twice.** Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -v
PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -v
```

Both runs must have identical test counts and zero skips; no root access, private Home access, Authority access or Provider call is allowed.

- [ ] **Step 4: Run static checks.** Run:

```bash
python3 -m py_compile \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git diff --check
git diff --exit-code bd619065577d2d4d5c6d6fb2b0d54161f9146d50 -- tools/ghb_phase1b docs/evidence/20260805-ghb-stage-d-test-receipt.json
bash starter-pack/scripts/verify-workflow-self-check.sh
```

- [ ] **Step 5: Update root state accurately.** Mark `local-tdd=pass`, `independent-source-review=pending`, `root-host-execution=blocked`, `F74=open`; record exact commands, counts and digests without claiming private host verification.

- [ ] **Step 6: Commit.** Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py task_plan.md findings.md progress.md
git commit -m "test(stage-d): close private evidence adversarial matrix"
```

---

### Task 8: Prepare and obtain independent source review

**Files:**
- Create: `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review-handoff.md`
- Reviewer-created after review: `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json`
- Modify after verdict: `task_plan.md`
- Modify after verdict: `findings.md`
- Modify after verdict: `progress.md`

- [ ] **Step 1: Freeze the exact implementation commit.** Require a clean worktree, then compute:

```bash
git rev-parse HEAD
sha256sum \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git diff --exit-code bd619065577d2d4d5c6d6fb2b0d54161f9146d50 -- tools/ghb_phase1b docs/evidence/20260805-ghb-stage-d-test-receipt.json
```

- [ ] **Step 2: Write the handoff with exact facts.** Include the approved design, implementation plan, exact commit, exact file digests, exact proposed child argv, all test commands/results, trust boundary and explicit unsupported claims.

- [ ] **Step 3: Request an isolated source-bound review.** Reviewer must not inherit implementer conclusions as proof. It must inspect code, independently run the zero-model tests and return a closed JSON record with exact runner/verifier digests and verdict.

- [ ] **Step 4: Enforce the gate.** Only `verdict=PASS`, exact commit match, zero benchmark Runtime/Test Receipt drift and no S1/S2 unresolved finding permit Task 9. `INCONCLUSIVE` or `CHANGES_REQUIRED` returns to the affected TDD task and requires a new implementation commit plus a new review record.

- [ ] **Step 5: Commit the reviewer-owned record and root-state result.** Do not edit reviewer findings into a PASS. Suggested commit only after a genuine PASS:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review-handoff.md \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json \
  task_plan.md findings.md progress.md
git commit -m "docs(stage-d): record private evidence source review"
```

**Hard stop:** No root runner or private path inspection before this task records PASS.

---

### Task 9: Execute one zero-model private-state verification on the host

**Files:**
- External root-owned evidence only: `/var/lib/ghb-stage-d/deployment-reviews/`
- No tracked source changes before execution.

- [ ] **Step 1: Recheck source and deployment binding immediately before execution.** Confirm exact implementation commit, reviewed file digests, Deployment Record digest, Runtime/Test Receipt zero diff and unchanged public Deployment Record.

- [ ] **Step 2: Run exactly one root runner invocation.** The operator command must use the reviewer-produced source-review JSON and public Deployment Record. The runner creates its own unique run ID and prints only the final evidence directory plus SHA256SUMS file digest.

- [ ] **Step 3: Verify no external action occurred.** Confirm the evidence schema reports only verifier-local non-invocation facts, exact replay/Canary targets absent and Deployment Record Canary blocked. Do not infer host-global provider history.

- [ ] **Step 4: Freeze the evidence directory.** Preserve root ownership, file mode `0444`, directory mode `0555`; copy neither Provider Home nor Authority private bytes into the bundle.

- [ ] **Step 5: Stop on any nonzero or drift.** Preserve the failed immutable evidence package for review; do not retry in the same run ID, do not repair the deployed Generation in place and do not issue Canary authorization.

**Hard stop:** Task 9 is zero-model verification only. It does not authorize Task 10 conclusions until an independent reviewer reconstructs the bundle.

---

### Task 10: Independently reconstruct the host evidence bundle

**Files:**
- Reviewer-created: `docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md`
- Modify after verdict: `task_plan.md`
- Modify after verdict: `findings.md`
- Modify after verdict: `progress.md`

- [ ] **Step 1: Give the reviewer read-only access only to the root-owned evidence directory.** Do not grant access to Provider Home, credentials or Authority private storage.

- [ ] **Step 2: Independently recompute every digest.** Reviewer must verify `SHA256SUMS`, its separately supplied file digest, runner/verifier/review/record bytes, canonical JSON, FD pre/post identity, exact argv, child identity/network facts, source binding, private-state facts and stdout/stderr/exit relationships.

- [ ] **Step 3: Re-run semantic verification without trusting top-level pass.** Reconstruct each check from typed leaves. Reject derived `status`, summaries or operator statements as evidence leaves.

- [ ] **Step 4: Issue a bounded verdict.** PASS may support only:

```text
exact bd619065 deployment private-state evidence is reconstructible
F74 is closed for this deployment record and this verifier run
new Canary preparation review may begin
```

It must continue to deny M0, Instrument Attestation, Screen, Formal, production and any Provider-health claim.

- [ ] **Step 5: Update root state and commit.** If PASS, mark `private-evidence-review=pass / canary-preparation-review-eligible / canary-not-authorized`; if not PASS, preserve the blocker and return to the owning TDD task. Suggested commit:

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md task_plan.md findings.md progress.md
git commit -m "docs(stage-d): close private deployment evidence review"
```

---

### Task 11: Prepare—but do not issue—the next Canary gate

**Files:**
- Modify only after Task 10 PASS: `task_plan.md`
- Modify only after Task 10 PASS: `findings.md`
- Modify only after Task 10 PASS: `progress.md`
- Future external artifacts: fresh Authority Attestation and one-time Canary authorization package.

- [ ] **Step 1: Confirm every predecessor remains current.** Require exact deployment record, Runtime/Test Receipt, source review and execution review digests with no source or private-state drift.

- [ ] **Step 2: Prepare a new authorization request.** The request may ask for one Canary attempt, one model call and the existing 120-second ceiling, but must not self-authorize.

- [ ] **Step 3: Require a fresh Authority Attestation.** Any expired or previously observed Attestation remains unusable; replay/canary absence from Task 9 is only an input fact.

- [ ] **Step 4: Require fresh explicit user authorization.** Do not treat approval of this implementation plan, source review or private-state review as Canary authorization.

- [ ] **Step 5: Stop.** Execution of a Provider Canary belongs to a separate, explicitly authorized plan/run and is not part of this implementation plan.

## Verification Matrix

| Gate | Required evidence | Allows | Still blocks |
|---|---|---|---|
| Local TDD | repeatable zero-model tests, compile, self-check, Runtime/Test Receipt zero diff | independent source review | root execution, Canary |
| Independent source review | exact commit + runner/verifier digests + PASS | one root zero-model verifier run | Canary, M0, Attestation |
| Root host execution | immutable evidence directory + nonzero/zero truth preserved | independent evidence review | Canary |
| Independent evidence review | reconstructed typed leaves + bounded PASS | Canary preparation review | Canary execution until fresh user authorization |
| Fresh Authority + user authorization | new unconsumed package, exact live binding | one separately approved Canary | Screen/Formal/M0/production |

## Self-review

- Spec coverage: fixed identity, capabilities, no-new-privs, cwd/umask/env, source binding, inherited verifier FD, descriptor-safe private scans, network namespace, AF_UNIX-only Authority, narrow claims, immutable root evidence and two independent review gates each have an owning task.
- Scope control: runner/verifier/tests stay outside Runtime/Test Receipt; no database, service, dependency, model call, Permit, Canary or general assurance platform is added.
- Trust clarity: root/operator is trusted; reviewer verifies source before execution and evidence after execution; no self-written `pass` is accepted as a leaf.
- Placeholder control: all deployed commits, paths, fixed digests, identities and executable paths are concrete. Future runner/verifier digests are mechanically computed from the final implementation bytes and must be supplied by the independent source-review record before execution.
- Rollback: implementation files can be removed without touching deployed Runtime. A failed host run is retained as immutable evidence and never repaired in place.
- Completion boundary: Task 10 PASS closes only F74 and makes Canary preparation eligible; Task 11 deliberately stops before any external Provider call.
