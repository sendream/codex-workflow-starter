# Stage-D 私有部署证据闭环设计

## 1. 状态与目标

当前 e2 部署记录绑定：

- Runtime Commit：`bd619065577d2d4d5c6d6fb2b0d54161f9146d50`；
- Stage-D Source Digest：`sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`；
- Deployment Record Digest：`sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8`；
- Binding Set Digest：`sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f`；
- Exact Argv Digest：`sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e`。

Operator 部署检查报告 `48/48` 通过，Authority probe 通过，Provider calls 为 0，
Canary 未执行。独立 reviewer 已确认公开部署记录、只读 Source/Node、摘要和 owner/mode，
但 reviewer 身份不能遍历 `997:988`、mode `0700` 的 Provider Home、Termination、Replay
和 Canary 私有目录。由于原 operator 命令没有把 canonical stdout、stderr 和退出码保存成
可移交工件，部署后审查仍为 `INCONCLUSIVE`。

本设计只关闭这一项证据缺口：由一个 source-bound、零模型、Runtime 闭包外的验证器，以
client 身份在私有域内运行，将有限、脱敏、可重算的事实写入 root-owned 证据包。

成功后最多支持：

> 精确 `bd619065…` Runtime 的已部署私有 client 状态，与公开 Deployment Record 一致，
> 并可进入新的 Canary 准备审核。

它不授权 Canary，不建立 M0，不签发 Instrument Attestation，也不支持 Screen、Formal 或生产。

## 2. 采用方案

采用方案 A：一次性、可审查的独立验证器位于 Stage-D Runtime 闭包之外。

不采用以下方案：

- 把验证器加入 `tools/ghb_phase1b/`：会改变 Runtime Source Digest，要求重新部署并造成循环；
- 继续执行零散 shell 命令：缺少统一退出码、输入绑定和可重建证据；
- 放宽私有目录权限：会破坏 bounded Home 和 UID/GID 隔离合同；
- 让 reviewer 读取 `auth.json`：超出元数据审核范围，且没有必要。

## 3. 边界与不变量

### 3.1 固定执行身份

验证器必须以以下身份运行：

```text
real/effective/saved/filesystem uid = 997/997/997/997
real/effective/saved/filesystem gid = 988/988/988/988
supplementary_groups = []
NoNewPrivs = 1
CapInh/CapPrm/CapEff/CapBnd/CapAmb = 0
cwd = /
umask = 077
```

root runner 必须先创建独立 network namespace，再使用 `setpriv` 的精确 UID/GID、
`--clear-groups`、`--no-new-privs` 和清空 capability bounding set 的参数。环境由 `env -i`
重新构造，只允许冻结的 `PYTHONDONTWRITEBYTECODE`、`PYTHONPATH` 和 locale；Python、`unshare`
与 `setpriv` 均使用绝对路径。验证器从 `/proc/self/status` 核对四组 UID/GID、Groups、五组
capability 和 `NoNewPrivs`，同时核对 cwd、umask 和环境摘要，不接受命令行自报身份。

### 3.2 固定 Source 与输入

验证器只接受：

1. reviewer 在 host 执行前发布的 verifier source digest；
2. reviewer 在 host 执行前发布的 root runner source digest；
3. root-owned、只读的 verifier 与 runner bytes；
4. 公开 Deployment Record 的绝对路径和预注册 file digest；
5. 精确部署 Source Root；
6. 精确 Runtime Commit、Source、Binding Set 和 Exact Argv digest；
7. root runner 生成、不可复用的 `run_id` 和 `started_at_utc`。

验证器必须先验证 Deployment Record file digest 和闭合字段，再从记录派生 Provider Home、
Termination Root、Replay Registry 和 Canary Root。不得由 operator 通过额外路径参数替换这些
私有目标。

root runner 以 `O_NOFOLLOW` 打开 verifier，记录执行前 `fstat` 和 FD 内容摘要，并把同一 FD
作为 inherited FD 交给 `/usr/bin/python3.12 /proc/self/fd/<n>`；子进程不按第二条 pathname
重新打开 verifier。子进程退出后，runner 对同一 FD 再次 `fstat` 和重算摘要。前后 inode、
device、mode、owner、size、mtime 和 digest 任一变化均失败。运行目录必须由 root 以
`mkdir` 的 fail-if-exists 语义创建；已有目录或已有输出文件一律拒绝，不允许覆盖或续写。

该合同信任 host root/operator。它防止普通路径替换、证据重放和 UID 997 自行改写，但不声称
能够对抗恶意 root；若 root 不在信任边界内，必须改用远端签名执行服务，本阶段不实施。

### 3.3 Runtime 闭包不变

验证器的 tracked source 和测试放在 `tools/ghb_phase1b/` 及其 tests 之外，不改变：

- `sha256:23831d1d…472a` Stage-D Runtime Source Digest；
- 已部署 `/opt/ghb-stage-d/live-source/bd619065…`；
- 当前 Test Receipt 的 runtime/test-tree 绑定。

独立 reviewer 必须比较 `bd619065…` 到设计/验证器提交之间的
`tools/ghb_phase1b/` diff；任何变化都使本设计失效并要求重新部署。

### 3.4 零模型与凭据边界

验证器不得：

- 启动 Codex、Adapter、Bridge、Egress Guard 或任何 Provider client；
- 打开网络连接或创建 Provider 请求；
- 解析、打印、复制或返回 `auth.json` 内容；
- 输出环境变量、完整 argv 环境或文件正文；
- 创建 Canary、Replay、Permit、Receipt 或 Generation lease；
- 刷新 Authority Attestation 或签发授权。

root runner 必须使用独立 network namespace；该 namespace 不配置外部接口或路由。Linux
AF_UNIX Authority socket 仍通过现有文件系统路径访问。runner 记录 host/child netns inode，
verifier 记录自身 netns inode、接口和路由的闭合摘要；两者必须证明 namespace 已变化且不存在
外部路由。verifier 在导入 Authority client 前安装 Python audit hook，只允许 AF_UNIX socket；
任何 AF_INET/AF_INET6 socket 创建尝试立即失败并产生闭合错误码。

为重算 bounded Home digest，`validate_provider_home_shape()` 会顺序读取凭据文件原始 bytes，
但不解析或返回这些 bytes。输出必须明确记录 `credential_file_hashed=true` 和
`credential_content_emitted=false`，不能声称 `credentials_read=false`。

输出不再使用全局含义的 `provider_calls=0`、`canary_executed=false` 或
`canary_authorized=false`。只允许声明：

```text
provider_invocation_by_verifier = not-invoked
canary_invocation_by_verifier = not-invoked
replay_target = absent
canary_target = absent
deployment_record_canary_status = blocked
```

这些字段只描述本次隔离 verifier 和精确目标，不是整台主机的历史流量或授权证明。

## 4. 组件

### 4.1 Tracked runner 与 verifier source

计划文件：

```text
docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py
docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py
```

两者都是一次性审核工具，不是 Runtime 产品能力。

root runner 只负责：创建全新 root-owned 运行目录、验证并打开 reviewed verifier bytes、打开
stdout/stderr FD、建立 network namespace、以精确 `setpriv` argv 启动 UID 997 子进程、记录
exit code 和执行前后 FD 身份、封装并只读化证据包。它不得进入 Provider Home，也不得解析
verifier 的业务结果来替换退出码。

verifier 只使用 Python 标准库和精确部署 Source 中的：

- `validate_provider_home_shape()`；
- `stage_d_source_digest()`；
- `authority_root()`；
- `get_completion_authority().probe_details()`。

验证器不得导入 Adapter、Transport Canary、授权签发器或 Codex Bridge 执行入口。

### 4.2 TDD contract harness

计划文件：

```text
docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
```

测试同样位于 Runtime 和冻结 Test Receipt 范围之外，同时覆盖 runner 与 verifier。测试先以
临时目录、假 Authority seam 和假子进程证明 fail-closed 行为，再实现工具；不会伪造最终
host PASS。

### 4.3 Operator evidence directory

证据目录固定为：

```text
/var/lib/ghb-stage-d/deployment-reviews/<deployment-record-file-digest>/<run-id>/
```

父目录必须为 root-owned 且不可由 UID 997 写入；`run-id` 目录必须全新创建，任何同名目录都
fail-closed。验证器只通过预先打开的 stdout/stderr FD 输出，不获得对证据目录的写权限。
最终至少包含：

```text
runner.py
runner.sha256
verifier.py
verifier.sha256
input-binding.json
execution-record.json
stdout.json
stderr.txt
exit-code.txt
deployment-record.json
SHA256SUMS
```

`SHA256SUMS` 覆盖除自身外的全部工件；它自身的 digest 在交接消息和 review record 中单独记录，
避免循环摘要。

### 4.4 Independent reviewer

Reviewer 在执行前检查 runner/verifier source，并在独立 review record 中预注册两个 digest；
operator 不得自选或回填 digest。执行后 reviewer 只读取 root-owned 证据包，不读取
Provider Home。Reviewer 独立重算：

- runner、verifier、Deployment Record 和输出文件摘要；
- input binding、精确执行 argv、run id、时间和执行前后 FD/inode 事实；
- canonical JSON；
- Runtime Commit、Source、Binding Set、Exact Argv 绑定；
- 每个 check 的输入来源和最终状态；
- `stderr` 为空且 `exit-code=0`。

## 5. 验证器检查合同

所有检查都必须通过，才输出顶层 `status=pass`：

| check | OS/数据来源 | 通过条件 |
|---|---|---|
| process identity | `/proc/self/status` + `getgroups` | 四组 UID=`997`、四组 GID=`988`、Groups=`[]` |
| privilege state | `/proc/self/status` | `NoNewPrivs=1`，`CapInh/Prm/Eff/Bnd/Amb=0` |
| execution contract | cwd、umask、closed env、network namespace | 与 reviewer 冻结的 exact runner/setpriv contract 相等 |
| runner binding | runner 原始 bytes | 与 reviewer 预注册 digest 相等 |
| verifier binding | inherited verifier FD | 与 reviewer 预注册 digest 相等；执行前后 fstat/hash 稳定 |
| deployment record | 原始 bytes + closed parser | file digest、record type、状态和所有固定摘要相等 |
| deployed source | Git + `stage_d_source_digest()` | commit `bd619065…`、clean、无 remote、Source Digest 相等 |
| Provider Home shape | descriptor-relative 双扫描 + `validate_provider_home_shape()` | 父链无 symlink；文件 inode/stat/digest 前后稳定；安全 shape 与记录一致 |
| termination root | descriptor-relative `openat/fstatat` + `authority_root()` | 父链存在、无 symlink、目录 owner `997:988`、mode `0700`、路径相等 |
| Authority probe | `get_completion_authority().probe_details()` | 输出 closed projection：authority/algorithm/key/ledger-head/ready/append-only 及 canonical digest |
| replay target | 安全打开父目录后的 `lstatat` | 父目录存在且 owner/mode 正确；精确目标不存在 |
| Canary target | 安全打开父目录后的 `lstatat` | 父目录存在且 owner/mode 正确；精确目标不存在 |
| zero-model boundary | isolated net namespace + closed imports + 前后目标事实 | verifier 未调用 Provider/Canary；不作主机全局历史声明 |

Provider Home 的安全输出可以包含 `auth.json` 文件名、大小和摘要，因为用户已授权读取机密
元数据。摘要计算会读取文件 bytes，但不得解析或输出任何内容片段、字段名、token、账号或
认证状态；证据必须如实区分“为摘要读取 bytes”和“输出/解释凭据内容”。

## 6. 输出合同

成功输出必须是单行 canonical JSON，至少包含：

```json
{
  "record_type": "stage-d-private-deployment-verification-v1",
  "status": "pass",
  "runtime_commit": "bd619065577d2d4d5c6d6fb2b0d54161f9146d50",
  "source_digest": "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a",
  "deployment_record_digest": "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8",
  "binding_set_digest": "sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f",
  "exact_argv_digest": "sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e",
  "client_uids": [997, 997, 997, 997],
  "client_gids": [988, 988, 988, 988],
  "supplementary_groups": [],
  "no_new_privs": true,
  "capability_sets_zero": true,
  "network_namespace": "isolated-no-external-route",
  "credential_file_hashed": true,
  "credential_semantics_inspected": false,
  "credential_content_emitted": false,
  "authority_probe_digest": "sha256:<canonical-closed-projection>",
  "replay_target": "absent",
  "canary_target": "absent",
  "provider_invocation_by_verifier": "not-invoked",
  "canary_invocation_by_verifier": "not-invoked",
  "deployment_record_canary_status": "blocked"
}
```

实际输出还必须包含 verifier digest、Provider Home 安全 shape、Termination Root lstat 和每项
check 的闭合状态。输出不得包含自由文本成功解释。

失败时：

- 退出码非 0；
- 不输出部分 `pass`；
- stderr 只包含闭合错误码和非机密路径类别；
- 不把异常 repr、环境或文件内容写入工件；
- 不修改任何私有状态来“修复”失败。

## 7. 数据流

```text
reviewed runner/verifier digests + public deployment record
                  |
                  v
root runner creates O_EXCL evidence run and opens verifier FD
                  |
                  v
unshare-net -> setpriv -> UID 997:GID 988, no groups/caps, no-new-privs
                  |
                  v
read metadata inside private roots + Authority probe
                  |
                  v
canonical stdout / bounded stderr / exit code
                  |
                  v
root chmod 0444 + SHA256SUMS
                  |
                  v
independent reviewer recomputes and issues bounded verdict
```

## 8. TDD 与对抗测试

实现必须遵循 RED → GREEN → REFACTOR。最少负例：

1. UID、GID 或 supplementary groups 漂移；
2. saved/filesystem UID/GID 漂移；
3. `NoNewPrivs` 未开启或任一 `CapInh/Prm/Eff/Bnd/Amb` 非零；
4. cwd、umask、closed environment、network namespace 或 exact setpriv argv 漂移；
5. Deployment Record、runner、verifier、Source、Binding 或 argv digest 漂移；
6. verifier 在打开后被 pathname 替换，或执行前后 FD/inode/hash 变化；
7. 复用已有 run id、已有输出文件或可被 UID 997 写入的 evidence parent；
8. Provider Home 出现额外文件、symlink、错误 mode、摘要变化或双扫描期间被替换；
9. 错误输出包含 credential sentinel；
10. Termination/Replay/Canary 父目录缺失、symlink、错误 owner/mode，或目标已存在；
11. Authority probe 失败、closed projection 漂移或 digest 错绑；
12. 输出非 canonical、字段缺失、出现未知字段或使用全局 Provider/Canary 主张；
13. 任一检查失败时仍输出 `status=pass`；
14. `tools/ghb_phase1b/` 从 `bd619065…` 到 verifier 提交出现差异。

Host acceptance 必须真实以 `997:988` 执行一次；单元测试不能替代该结果。

## 9. 状态迁移与退出门

### 9.1 本设计完成

只表示设计已冻结。状态仍为：

```text
deployment_verification = pass (operator-supplied)
private_evidence_verification = pending
canary = blocked
deployment_record_provider_calls = 0 (operator-supplied / not independently established)
provider_invocation_by_verifier = not-yet-run
```

### 9.2 实现和本地测试通过

只允许把验证器交给独立 reviewer；不允许直接运行 Canary。

### 9.3 Host evidence 和独立 review 通过

最多更新为：

```text
deployment_private_evidence = pass
canary_preparation = eligible-for-fresh-authorization-review
canary = blocked
```

随后仍必须重新生成短时 Authority Attestation，并由用户审核一份新的、精确绑定的一次性
Canary authorization。任何历史、过期或不同 Runtime 的 permit 都不得复用。

## 10. 实施范围

本轮实现只允许：

- 上述独立 root runner、verifier 与相邻 TDD harness；
- operator 安装/执行命令；
- 证据包格式和 reviewer handoff；
- 根三文件状态同步。

禁止修改：

- `tools/ghb_phase1b/` Runtime；
- Stage-D Runtime Source Digest；
- Completion Authority 服务状态；
- Provider Home 内容；
- Canary、Screen、Formal、M0 或 Attestation gate；
- 用户业务项目或全局 Codex Home。
