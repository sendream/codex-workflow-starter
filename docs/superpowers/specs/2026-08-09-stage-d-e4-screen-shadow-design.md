# Stage-D e4 Screen Shadow Gate Design

**Date:** 2026-08-09

**Status:** Task 8.6 docs review round 0 FAIL 1/2/1; docs fix round 1 authorized and in progress, Task 9 blocked, external execution not authorized

**Generation:** `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

## 1. 结论与本轮终点

本轮采用 successor generation `ghb-stage-d-g10-gpt-5p6-sol-high-e4`。e3 从未进入 live，记为
`superseded-before-live / historical-parse-only`，不记 terminal failure，也不再接受任何新 live
authorization。e3 的 source-only review PASS 仍是历史源码证据，但不能授权 e4，也不能被解释为
push、host-bound、Canary 或 Screen readiness。

本轮唯一允许达到的外部终点是：同一个最终冻结 e4 candidate 上，完成一次 Transport Canary，随后
完成一批 40-trial Stage-D Screen shadow，并由独立 reviewer 复核 Screen 证据，然后强制停止。整个
外部执行窗口最多 `1 + 40 = 41` 次保守模型调用。这个终点只称为 **provider-backed Stage-D Screen
shadow evidence**；因为本仓库不是业务仓库、用户未提供真实业务项目路径，所以不得称为真实业务
生产试点、生产验证、生产流量或 production readiness。

Formal record/packet 的 pure parser/validator 可在 e4 runtime 中实现并以零模型测试覆盖；但所有
public/CLI/operator execution entrypoint 本轮机械 hard deny，不能签发或消费 Formal 120 permit。M1、M2 qualification、Deployment Experiment Protocol、
probation、WorkBuddyBench、Evolver 与任何 production rollout 全部保持 `blocked`。

## 2. 为什么必须新建 e4

当前 e3 合同把 Generation、授权 phase、route/readiness schema 和 Canary receipt 绑定到旧代码。
为 Screen 增加 admission、per-trial evidence root 和 Receipt v3 会改变 live phase code 与可验证摘要。
如果先执行 e3 Canary 再改代码，e3 receipt 不能作为 e4 Screen 的同代 predecessor，且 source、manifest、
route、host 与 Authority 绑定都会失效，必须重复 Canary。故顺序必须是：先完成并复核全部 e4 runtime
变化，最终冻结一次，再在这一个精确冻结候选上依次运行 Canary 与 Screen。

备选方案均拒绝：

- 先跑 e3 Canary 再补 Screen：破坏同代 predecessor 和 immutable candidate 约束。
- 让 e3 live validator 同时接受 e3/e4：扩大 live 接受面，并使 historical parse 变成历史执行许可。
- 本轮直接推进 Formal/M2/probation：缺少真实业务项目、正式样本与部署实验协议，且超出最短审查优先路线。

## 3. 权威状态与声明边界

Task 0 完成后仅建立书面设计和 TDD 路线，不建立 runtime、push、host、Authority 或 live 资格。
后续状态单向推进：

1. `e4-plan-only`
2. `e4-local-implementation-review-complete`
3. `e4-authority-anchor-protocol-local-complete`
4. `e4-authority-source-closure-reviewed`
5. `e4-final-candidate-frozen / source-qualified / authority-execution-locked`
6. `e4-clean-evidence-review-complete`
7. `e4-pushed-and-remote-reviewed`
8. `e4-host-bound-and-authority-state-released`
9. `e4-canary-pass`
10. `e4-screen-admitted`
11. `e4-screen-shadow-review-complete / stop`

任一步未通过都不能跳级。Task 15 的最佳结论也只是 `screen-shadow-reviewed / mandatory-stop`；它最多
允许请求一个新的 Formal 设计/Generation 评审，不允许在 e4 本轮请求或签发 Formal authorization，
更不是 Formal、M1、M2、probation 或 production PASS。

## 4. 冻结执行图

```text
local TDD + task reviews
        |
        v
local authority-anchor protocol (Task 8.5; no Authority call/release)
        |
        v
fixed owner source closure + isolated launcher (Task 8.6; local only)
        |
        v
final e4 source eligibility freeze (Task 9; Authority lock remains closed)
        |
        v
clean evidence + independent source review (Task 10)
        |
        v
separately authorized push + remote review (Task 11)
        |
        v
host deploy + bounded Home + Completion Authority state release (Task 12)
        |
        v
fresh one-time Canary permit -> 1 Canary (Task 13)
        |
        v
short-lived operator risk acceptance + independent review + Screen permit (Task 14)
        |
        v
40 Screen shadow trials + independent review (Task 15)
        |
        v
MANDATORY STOP
```

Task 9 之后禁止修改 `tools/ghb_phase1b/`、相关 runtime tests、benchmark、authorization schema 或
live operator logic。若任何此类字节变化，所有 Task 9 之后的 evidence、push/host 绑定、Authority、
permit 与 live 结果立即 stale，必须新建 successor generation；不得在 e4 内“补一个小修复”后继续。

Task 1 首先建立 authority-owned global external-execution lock，并在 packet issuer、public coordinator、
live boundary 三个最早入口同时检查；检查必须早于 permit、ledger、Adapter、Guard 与 `Popen`。Task 1–8
期间该锁同时拒绝 e3 与 e4：e3 即使旧路径仍存在也不可执行，e4 的新对象只可由纯 parser、builder、
validator 和 fake-upstream test 调用。每个中间提交都必须使
完整 Stage-D suite GREEN；不得提交“测试暂红、下一 Task 再接线”的半迁移状态。Task 8.5 先以 local-only
TDD 建立 authority-backed active-state / external monotonic anchor 协议，但不得连接真实 Authority、不得向
部署路径发布 active state、不得对真实 generation 执行 release。Task 9 才在一个提交内完成唯一一次 source eligibility switch：冻结唯一 Screen
schedule，并以最后一次源码编辑把 live schema/validators 切到 e4；global authority lock 继续同时拒绝 e3/e4。
Task 9 的精确状态只能是
`e4-final-candidate-frozen / source-qualified / authority-execution-locked`。source switch 后只能在 runtime
closure 外生成派生摘要、运行验证和提交，不能再改 runtime/test code。若 Task 8.5 或任何 dormant 合同未
通过独立 review，Task 9 停止。Task 8.5 fix round 5 的最终 review 仍有两个 High：反射式 code fingerprint
不能闭合 nested global constants，且 Python package 解析前仍可由 `sitecustomize` 预载 ambient `tools`。
因此该 reflection/bootstrap 不再是 Task 9 权威 gate；Task 9 在 Task 8.6 docs review 与 implementation review
均达到 Critical/High/Medium=`0/0/0` 前保持 blocked。

lock record 类型固定为 `stage_d_external_execution_lock_v1`，authority-owned state 至少包含
`locked_generations={e3,e4}`、`permanently_locked_generations={e3}`、source/runtime digest、revision 和
self digest；以 owner/mode/inode checks、同一互斥锁、file+directory fsync、atomic rename 更新。三个入口
只能调用同一个 `assert_generation_execution_allowed()`，locked 时 exact deny
`generation-execution-locked`。Task 8.5 定义 active record 和 external anchor 的闭合 schema、单调 revision/
head 链、different-UID Authority proof 以及 crash-safe local publication protocol；它只允许 synthetic/local
验证。Task 9 只冻结该协议与 ledger header，不改变 authority-owned deployment state。Task 12 才可在 exact
pushed host 上，由 different-UID Completion Authority 将 exact commit/source/runtime、lock revision/self digest、
schedule/ledger header 绑定到 fresh external monotonic head，并原子发布
`locked_generations=[e3] / permanently_locked_generations=[e3] / dormant_only=false`。任何操作都不得移除 e3，
不得接受 null/same-UID/caller 声称的 anchor，也不得创建绕过 global record 的第二套 allowlist。

生产边界必须机械不可自证。公开的 `publish_authority_execution_state(...)` 与
`verify_current_external_execution_anchor(...)` 不接受 Authority object/Protocol、UID、head、transport、callback
或 verifier 参数；它们只能内部调用 `get_completion_authority()` 取得固定 concrete
`ExternalCompletionAuthority`，连接 pinned socket，并以 kernel socket peer UID 和 Authority service 的 current
execution head 为准。公开 binding 只允许 closed source/runtime/schedule inputs，拒绝 Authority UID/head/token、
`test_only` 与 unknown keys；Authority-derived fields 必须由 wrapper 内部填入。`completion_authority_service.py` 固定拥有 `execution_anchor_current`、
`execution_anchor_prepare`、`execution_anchor_commit` 三个 closed socket operation 和 append-only external head
ledger；`authority_deployment.py`、external lock/ledger 拥有 concrete client 与事务 wrapper；
`authority_deployment_cli.py` 只拥有调用同一 wrapper 的 exact operator CLI，不能另写 release 逻辑。

synthetic 正向测试只能调用 private `_..._for_test` seam，要求 exact `allow_test_seam is True`、内部 concrete
test authority 类型和由测试创建的临时 root；产物必须带 `test_only=true`。production validator、部署函数与
operator CLI 无条件拒绝 `test_only=true`，private seam 不导出也不得被 production caller 引用。duck type、
subclass、fake、same UID、caller head/UID 和替换 transport 在所有生产入口都必须在下游 effect 前拒绝。

三层状态彼此独立且不可互推：Task 9 的 source eligibility 仅说明 frozen bytes 合格；Task 12 的 authority-state
release 仅说明 different-UID external anchor 下 e4 不再处于部署态 generation lock；Task 13/14 的 one-time
permit 才分别授权一次 Canary/Screen phase。任一层缺失时 permit、ledger、Adapter、`Popen` 与模型调用均为 0。

### 4.1 Task 8.6 权威 source closure

Task 8.6 采用 successor A：固定 protocol-owner source closure 加 Python package 解析前的 isolated launcher。
继续扩展反射式 fingerprint（方案 B）与手写语义 manifest（方案 C）均拒绝；前者无法证明任意 nested/global
语义依赖闭合，后者重新引入 owner 与镜像清单漂移。旧 `_protocol_code_*` / owner reflection 不再具有
admission authority；实施时删除，或仅保留为明确标记的非门禁诊断，Task 9、review packet 与任何 release
判断都不得读取它的结果。

唯一权威闭包是以下 exact order 的 13 个 checkout-relative production paths；既不 glob，也不递归发现，
不含 tests、evidence、expected digest 或 `tools/ghb_phase1b/__init__.py`：

1. `tools/__init__.py`
2. `tools/ghb_phase1b/external_execution_lock.py`
3. `tools/ghb_phase1b/execution_ledger.py`
4. `tools/ghb_phase1b/generation_termination.py`
5. `tools/ghb_phase1b/completion_authority_service.py`
6. `tools/ghb_phase1b/authority_deployment.py`
7. `tools/ghb_phase1b/authority_deployment_cli.py`
8. `tools/ghb_phase1b/authorization.py`
9. `tools/ghb_phase1b/live_boundary.py`
10. `tools/ghb_phase1b/coordinator.py`
11. `tools/ghb_phase1b/adapter.py`
12. `tools/ghb_phase1b/transport_canary.py`
13. `tools/ghb_phase1b/protocol-api-digest`

前 11 个 Python path 来自 Task 8.5 原始 production Files allowlist；`tools/__init__.py` 是 round 5 已增加的
bootstrap package owner；最后一项是 Task 8.6 launcher。去重后只有上述集合具有权威，CLI 已作为第 7 项，
不能再靠注释、export 或 import graph 动态增删 owner。

canonical closure record 的 exact closed schema 为：

```json
{
  "record_type": "stage_d_authority_protocol_source_closure_v1",
  "schema_version": 1,
  "operating_system": "linux",
  "shell_path": "/bin/sh",
  "shell_real_target": "/usr/bin/dash",
  "python_path": "/usr/bin/python3",
  "python_real_target": "/usr/bin/python3.12",
  "python_implementation": "cpython",
  "python_major_minor": "3.12",
  "files": [
    {"path": "tools/__init__.py", "size": 1, "sha256": "sha256:<64-lowercase-hex>"}
  ]
}
```

示例 `files` 只展示元素形状，不是完整 record；实际 list 必须逐项等于上述 13-path order，每项 keys exact
`path,size,sha256`，`path` 为无空段、`.`、`..`、反斜线、NUL 或绝对前缀的 NFC ASCII relative path，`size`
为非负 exact int 且等于稳定 descriptor 的 byte count，`sha256` 为该文件 exact bytes 的 SHA-256。
top-level keys 必须与示例完全相等。`operating_system` 由 launcher/CLI 共同验证为 Linux；`shell_path` 与
`python_path` 是 exact invocation paths，real target 通过继承 descriptor 与 `/proc`/nofollow re-resolution
验证并进入 record，本冻结环境分别 exact `/usr/bin/dash`、`/usr/bin/python3.12`。`python_implementation` 取
`sys.implementation.name` 且必须 exact `cpython`；`python_major_minor` 取执行 interpreter 的 `major.minor`，
本冻结环境 exact `3.12`。OS、shell/interpreter target、implementation 或 major/minor 不等即改变 digest 或
fail closed。

record 使用 UTF-8、`ensure_ascii=false`、`allow_nan=false`、lexicographic key order、无 insignificant whitespace
的 JSON（Python 等价参数 `sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False`），末尾不加
换行；权威值为 `sha256:` 加该 canonical JSON bytes 的 lowercase SHA-256。launcher/owner source 中不得嵌入
expected closure digest；因此 launcher 自身进入 closure 不产生 digest fixed point。CLI stdout 只输出该值加
一个 LF，stderr 为空。

权威 digest branch 必须位于 `authority_deployment_cli.py` 中 `__package__` 赋值、`sys.path` 修改和任一项目
import 之前；该 branch 只执行 stdlib 与同文件 descriptor reader。普通 Authority CLI 的
`authority_deployment`/`generation_termination` imports 全部延迟到 digest branch 已 exact exit 之后。launcher
路径下不得 import `tools`、`tools.ghb_phase1b`、`generation_contract.py` 或其他 project module，也不得读取或
执行 checkout `__pycache__`/`.pyc`；直接/module convenience paths 缺少 launcher 继承 descriptors 时拒绝。

每个 path 必须从继承且已核对 device/inode 的 checkout root directory descriptor 开始逐段 descriptor-relative
打开：中间段 `openat(..., O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)`，leaf
`openat(..., O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC)`，随后先 `fstat` 要求 regular file、`st_nlink==1`，
通过后才允许 `read`。`O_NONBLOCK` 保证 FIFO/device/socket 负例不等待 producer；读取循环处理 `EINTR` 与
short read 直到 EOF。首次读取前保存从 filesystem root 到 checkout root 的每级 physical ancestor、closure
每级 component/parent/leaf 及 inherited CLI fd 的 device/inode/type identity；所有 13 files 读取完成后从 `/`
和 inherited root fd 重新 nofollow 遍历每一级并逐项相等。读取前后 size/link-count/type 与 actual byte count
也必须一致。symlink、hardlink、FIFO/其他非 regular、ancestor/root/parent/leaf rename/replace、截断/增长、
short-read 丢字节、owner path 缺失、inherited CLI fd 与 closure CLI leaf 不同或 checkout physical root 漂移
全部拒绝，不回退到 `Path.resolve()`、普通 `read_bytes()`、import-derived path 或仅比较字符串 realpath。

新 executable launcher 固定为 `tools/ghb_phase1b/protocol-api-digest`，接口 exact no-argument，host contract
冻结为 Linux。它只用 `/bin/sh` builtins 和 `/proc` 在 Python 前完成：拒绝 extra args 与 launcher symlink；
physical `cd -P` 到 checkout；分别打开固定 inherited fd 6/7/8/9 指向当前 shell real target、checkout root、
`/usr/bin/python3` 当时 real target、canonical CLI，并保存/交给 CLI 复核各自 device/inode。随后通过
`/usr/bin/env -i LC_ALL=C` 建立不含 HOME/PATH/任何 `PYTHON*` 的最小环境，从已打开 interpreter fd 执行
`/proc/self/fd/8 -I -S /proc/self/fd/9 protocol-api-digest`；不按 pathname 二次选择 interpreter/CLI。
Python 启动后，CLI 在项目 import 前要求 `/proc/self/exe` 与 fd 8 identity 相同、fd 9 是 root fd 7 下 exact
CLI leaf，并重新解析 `/bin/sh`、`/usr/bin/python3` real targets 与 fd 6/8 identity；symlink/target drift 拒绝。
`-I` 忽略 caller Python/user-site/cwd search state，`-S` 阻止 `site`/`sitecustomize`。不得相信 cwd、caller env、
已导入的 `tools`、manifest/digest/output/root/fd 参数。extra args（包括 `-h`、`--help`、`--`）在启动 Python
前非零退出且 stdout 为空。Task 9 只执行此 launcher，不再直接执行 Python script/module form。

13-path closure 对 Task 8.6 implementation commit 产生 baseline digest。Task 9 必须把 closure 分成两个集合：

- 10 个 immutable owners：`tools/__init__.py`、`external_execution_lock.py`、`execution_ledger.py`、
  `generation_termination.py`、`completion_authority_service.py`、`authority_deployment.py`、
  `authority_deployment_cli.py`、`adapter.py`、`transport_canary.py`、`protocol-api-digest`，相对 Task 8.6 commit
  byte-for-byte zero diff；
- 3 个 Task 9 selectors：`authorization.py`、`live_boundary.py`、`coordinator.py`，只允许 Task 9 file allowlist 中
  已 review 的 exact selector patch，除此之外零差异。

Task 9 source switch 后从 exact Task 9 tree 再运行同一 launcher/independent reader，生成 post-switch 13-path
digest。freeze/review record 同时绑定 exact Task 8.6 baseline commit+digest、Task 9 selector-diff digest 和 exact
Task 9 post-switch digest；baseline/post-switch 因三个 selector 的有意变化通常不同，不要求或暗示相等。

## 5. e4 合同版本与历史读取

| object | e4 live version | historical rule |
|---|---:|---|
| Generation / Auth Route | route contract v2 | e3 v1 只读解析；live admission 只接受 e4 v2 |
| Route Readiness / Readiness Manifest | v3 | readiness v2 由独立 historical parser 只读解析；不可用于 e4 live |
| Transport Canary report | v3 | e3 v2 只读解析 |
| persisted Canary receipt | v2 | e3 v1 只读解析 |
| Egress Receipt | v3 | v2 可历史解析；e4 live 必须 v3 |
| Short-Lived Operator Risk Acceptance | v1 | e3 不存在，不允许合成或回填 |
| Generation/Phase Execution Ledger | v1 | e3 无此 ledger；e4 live 必须使用，不能从旧 report 推导 |

Network Policy 与 Egress Guard 若网络语义不变可保留 v2 schema，但其 digest 必须绑定 e4 route contract，
live validator 必须拒绝 e3 digest。兼容读取器与 live admission verifier 必须分开：兼容意味着可解释旧
记录，不意味着可执行旧 Generation。

## 6. Short-Lived Operator Risk Acceptance

Provider backend identity、Epoch 与 Catalog 在当前 ChatGPT path 均不可获得。因此 e4 不再使用
“provider drift freshness”或“fresh provider observation”表述，也不声称 provider freshness、backend
identity、backend continuity、availability 或模型版本确认。Screen 前置只允许一个闭合的
`stage_d_short_lived_operator_risk_acceptance_v1`：它表示具名 operator 在一个短窗口内接受“沿同一冻结
route 继续进行有限 Screen shadow”的剩余风险，claim 固定为
`short-lived-same-route-risk-accepted / backend-and-epoch-unavailable`。

该 record 是 closed schema，至少包含：

| field | contract |
|---|---|
| `record_type`, `schema_version` | exact `stage_d_short_lived_operator_risk_acceptance_v1`, `1` |
| `authorization_phase` | `screen`；`formal` 仅供 dormant pure validator 测试 |
| `experiment_generation`, `model`, `reasoning_effort` | exact e4 / `gpt-5.6-sol` / `high` |
| `provider_evidence_status` | exact `backend-and-epoch-unavailable` |
| `claim` | exact `short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity` |
| `collector_identity_digest`, `operator_identity_digest`, `reviewer_identity_digest` | stable non-secret identity digests |
| `collection_method` | closed method id for the approved same-route, non-secret host/operator fact collection |
| `collected_at_utc`, `accepted_at_utc`, `not_after_utc` | canonical UTC；acceptance window at most 900 seconds |
| `raw_nonsecret_artifact_digest` | digest of the retained non-secret acquisition artifact；raw secrets forbidden |
| `acquisition_record_digest`, `review_record_digest` | canonical acquisition and independent review records |
| `review_verdict`, `independence` | exact `accept-risk` and `true`; reviewer differs from collector and operator |
| route/source/host digests | exact source/runtime/manifest/endpoint/config/resource/Home/Auth Route/Policy/Guard bindings |
| `predecessor_receipt_digest` | Screen binds exact successful e4 Canary；Formal validator binds exact Screen report |
| `predecessor_review_digest` | Screen risk review digest；Formal validator additionally binds Screen result review |
| `self_digest` | digest over canonical record without this field |

900 秒只限制 operator risk acceptance 的使用窗口，不是 provider observation freshness。record 在 packet
validation 和 Screen live entry 两次检查 `accepted_at <= now <= not_after`；时钟回退、future timestamp、
身份未绑定、reviewer 不独立、raw artifact 缺失、verdict/route/predecessor/digest 漂移均 fail closed。
authorization packet 绑定 `operator_risk_acceptance_digest` 与 `operator_risk_review_digest`。risk record、
review、readiness 和 permit 是四个不同对象，任一都不自动产生 user authorization。

## 7. 相位授权

| phase | `model_digest_kind` | predecessor | admission bundle | call cap |
|---|---|---|---|---:|
| Canary | `route-contract` | null | prohibited | 1 |
| Screen | `operator-risk-acceptance` | exact successful e4 Canary receipt | short-lived Screen risk record + independent review | 40 |
| Formal | `operator-risk-acceptance` | exact Screen report + independent Screen review | pure packet validation only; execution hard-denied | 0 executable this round |

Canary 与 Screen 必须使用不同 authorization domain、nonce registry、phase scope 和 permit。Canary PASS
不自动签发 Screen。Screen 的 permit 签发、验证、消费需明确用户授权，并绑定 exact pushed commit、host
evidence、Authority attestation 和 risk record。Formal 本轮没有 permit issuer/consumer：仅允许 side-effect-
free bundle/packet parser/validator；所有 public、CLI、operator/coordinator Formal 入口必须在 permit
consumption、execution-ledger reservation 和 `Popen` 之前机械拒绝 `formal-disabled-this-round`。

## 8. Generation/Phase Execution Ledger

e4 live 以 authority-owned、持久、原子更新的
`stage_d_generation_phase_execution_ledger_v1` 作为调用上限和 phase closure 的唯一状态源。它按
`experiment_generation + authorization_phase` 建立唯一 namespace；一个 e4 Generation 只能建立一个
Screen phase。Screen 从 `unopened` 单向进入 `open`，再进入 `closed`；`closed` 在任何新 permit、进程
重启或主机重启后都不可重开。Canary 和 Screen 共享 generation 总上限 41，Screen 独立上限 40。

Task 9 冻结的 40-slot schedule 预先写入 ledger header。ledger 分离两个守恒量：

- `attempt_record_count`：所有 reservation/attempt record 的数量；它不是模型调用数。每个 Screen slot
  最多两个 attempt records（原 attempt + 最多一个 replacement），整个 Screen 最多 80 条 attempt records。
- `conservative_model_call_count`：`invocation_started=true`，以及 crash/orphan 后无法持久证明未启动的 attempt
  均计 1；Screen 上限 40，Generation 总上限为 Canary 1 + Screen 40 = 41。

每个实际尝试使用单调递增、不可复用的 `attempt_ordinal`，并以原子事务完成：

1. `reserve_attempt(slot_id, permit_digest, evidence_root_digest, replacement_of)`：持锁验证 generation、phase、
   schedule、permit、slot、Screen/total cap，追加 immutable `reserved` record 并 fsync；
2. 在任何 `Popen` 前原子写入 `invocation_started=true`；该标记一经 true 永不回退，并保守计入模型调用；
3. `commit_attempt(...)` 写入 success 或 typed failure、Receipt v3 digest、diagnostic digest 和终态；每一种
   validation/infra/provider/crash failure 都必须留下 record，不允许删除、覆盖或只写 aggregate；
4. 进程重启时恢复 orphan reservation：无法证明 invocation 未开始的 reservation 按
   `invocation_started=true` 计入 conservative call count 并关闭其 attempt；只有已提交、持久化
   `invocation_started=false`、`failure_stage=pre-popen`、`popen_attempted=false`、带 typed infrastructure
   failure 与完整 proof digest 的原 attempt
   才可建立 replacement。每个 slot 最多一个 replacement；replacement 必须带
   `replacement_of=<original ordinal>`，不能 replacement-of-replacement，也不能产生第三个 attempt record。

reservation、transition、commit 和 phase close 使用同一 owner/mode/inode-checked lock、append/canonical
snapshot、file+directory fsync 和 atomic rename 规则。跨 permit、跨 restart、crash window、replacement、
第 41 个 counted Screen call、第 42 个 counted generation-total call、单 slot 第三个 attempt、第二个
replacement、重复 ordinal/root、closed phase reopen 都必须在出站前 fail closed。pre-invocation attempt
record 不消耗模型调用 cap，但仍永久保留并受 per-slot attempt/replacement cap。permit registry、execution
ledger 与 Receipt 是相互校验的不同状态源，不能靠任一单独对象推导另两个对象已成功。

Task 12 的 `initial-release` 和进入 Task 13 后每次 ledger `reserve_attempt`、
`mark_invocation_started`、`commit_attempt`、`close_execution_phase` 都必须使用同一个 Authority-backed
transition transaction；current anchor 不是一次性启动条件，也不能用只读“重验”代替写事务：

1. 持有 owner/mode/inode-checked 本地 mutex，读取 lock/ledger exact before bytes、revision+self digest 与 recovery
   journal，再从 different-UID Authority 读取 current committed head。unavailable、head/binding 不等于本地预期
   时，在任何本地状态 transition 和下游 effect 前拒绝。
2. 对 exact raw lock/ledger before bytes 分别计算 `lock_before_bytes_digest` 与
   `ledger_before_bytes_digest`，再纯计算 `proposed_after_core`。core 只含这两个 opaque canonical SHA-256 scalar、
   transition kind、after 业务字段与 next revision、attempt ordinal、permit/evidence-root/receipt digests、exact
   pushed commit/source/runtime、schedule/ledger header；绝不嵌入 raw before bytes、其 object/tree/serialization 或
   任一 Authority head（previous/current/reserved/next）。两个 digest 的字段名只能是上述 exact names，值只能是
   sibling raw bytes 的重算结果，不得替换、包装、拼接或伪装为 Authority head；closed validator 对 core 的所有
   nested field names 与 scalar values 递归拒绝 raw-before/head smuggling。把 exact raw lock/ledger before bytes 作为
   core 之外的两个 journal sibling payload 分别持久化并 fsync，再持久化/fsync core 与
   `prepare_attempted=false`；三者都只是 recovery metadata，不发布 state transition。任何 outbound prepare 前
   fsync `prepare_attempted=true`。
3. 在 prepare 输入中，previous head 只作为 core 之外的独立参数调用
   `execution_anchor_prepare(expected_previous_head, proposed_after_core)`。Authority prepare durable record 精确绑定
   tuple `(expected_previous_head, core_digest)`，幂等返回同一 opaque prepare token 与唯一
   `reserved_next_head`；同一 tuple replay 返回同一 pair，同一 expected head 的不同 core 拒绝。client 在
   owner-only journal fsync token、reserved head 与 Authority prepare record digest。
4. 先从两个 saved journal siblings 读取 raw before bytes，重算两个 digest，并要求与 saved core 中的 exact
   `lock_before_bytes_digest` / `ledger_before_bytes_digest` 相等；再使用 verified siblings、saved core、prepare
   record 与 reserved head 构造 exact final lock/ledger after canonical bytes 与 self digests。final candidate 通过
   prepare token/digest 继承 tuple binding，并显式闭合相同的两个 before-bytes digests、
   `expected_previous_head`、`reserved_next_head`、`core_digest`、token digest、exact final bytes+self digests、
   exact final-after digests 与全部 transition bindings；candidate 也不嵌 raw before bytes。将 exact final bytes
   与 candidate fsync 后才能 commit，之后不得重算或补写 head。
5. `execution_anchor_commit(token, final_candidate)` 验证 candidate 是该 token/core/reserved head 的唯一闭合扩展，
   append commit 并只把 Authority current head 推进到同一个 `reserved_next_head`；exact token/candidate replay
   幂等，不得在 commit 时生成或替换 head。
6. Authority commit 后才把 journal 中 byte-identical final after bytes atomic rename + file/directory fsync；再次
   查询 Authority current，核对 candidate/reserved head/local bytes 后原子 finalize journal。

crash recovery 冻结为五个窗口：任一恢复分支先重算两个 raw-before sibling digests，并要求与 core、已有
candidate 中相同字段 exact equality；missing sibling 或 digest drift 一律 fail closed。core fsync 后/prepare 前仅在
持久证明 `prepare_attempted=false` 时可丢弃，否则必须 exact re-prepare；prepare 后/final bytes fsync 前只能幂等
重取相同 token+reserved head 并由 verified siblings + saved core 构造 final；final bytes fsync 后/commit 前只能提交
saved candidate；Authority commit 后/local publish 前只能发布
byte-identical saved final bytes；local publish 后/finalize
前只能在 Authority current、candidate、local bytes exact equality 时 finalize。prepare 前未完成 core fsync 则
保持 before；若只完成一个或两个 raw-before sibling fsync 而没有 complete core，则这些 orphan siblings 不构成
新 crash window、不允许 prepare，可在确认 complete core 缺失后丢弃。missing/ambiguous journal、local-ahead、
完整恢复所有本地 lock/ledger/head/history/journal、old external
head replay、raw-before/core/candidate digest drift、reserved-head/token/core/candidate drift 或 Authority unavailable
全部 fail closed。packet issuer、
public coordinator、live boundary 的每个 earliest seam 另调用 fixed production verifier；每个 ledger operation 则
提交并推进 external head。所有失败路径的 permit continuation、ledger continuation、Adapter、`Popen` 与模型调用均为 0。

## 9. Per-trial Evidence Root 与 Egress Receipt v3

每个 live 调用必须拥有唯一、预先分配、不可复用的 evidence root：

```text
<generation-root>/<phase>/<run-id>/<zero-padded-call-index>-<trial-id-digest-prefix>/
```

协调器必须把该 root 显式传入 `AgentRequest.evidence_root`。不得使用共享 root、临时默认 root 或由
Adapter 猜测 root。创建时要求父目录 owner/mode/type 正确、目标不存在、无 symlink；调用后以
descriptor-relative 方式读取并封存。Screen 的 40 个 roots 必须彼此不同，且任何 duplicate trial id、
index gap、root reuse、existing leaf、owner/mode drift 都在出站前拒绝。

Egress Receipt v3 在 v2 的 route/policy/guard/request/response/diagnostic 绑定基础上增加：

- `authorization_phase`
- `trial_id_digest`
- `call_index`
- `schedule_digest`

Receipt 的 closed schema、canonical bytes、atomic persistence 与 failure-path 持久化保持强制。每条
Screen result 必须一一绑定 execution-ledger attempt ordinal、schedule slot、phase permit consumption 和
唯一 evidence root。协调器汇总
只能引用 receipt digest，不能重新解释裸 stderr。`outer-stderr.bin`、receipt、diagnostic、request 与
response leaf 都位于该 trial root，避免 40 调用覆盖或混写。

## 10. Screen shadow 执行合同

Screen schedule 只能在 Task 9 唯一冻结，为 8 个 task × 5 个 arm 的 40 个预注册 slot；Task 14 只能
验证并绑定其 canonical digest，禁止生成、排序、替换或重冻结 schedule。每个 slot 还绑定 arm-specific
decision contract：输入 schema digest、允许的 evaluator/oracle input digests、明确排除的 hidden answer/
candidate-output/post-treatment inputs、arm-specific decision rule、threshold digest 和 expected failure
classification。oracle 只能读取冻结的 task/arm public inputs 与预注册 evaluator inputs，不能读取同批
candidate output 来生成 threshold 或标签。

Task 15 只执行该 schedule。禁止 adaptive
selection、追加试验、失败后重跑、把 Canary 计入 Screen 40，或用一个 trial 替换另一个 trial。
仅当预注册合同已定义、且持久 proof 证明模型调用从未开始的基础设施失败，才允许在同一 slot 内执行
一次 mechanical replacement；每 slot 最多两个 attempt records、最多一个 replacement；replacement 仍受
总模型调用硬上限 40，原失败和 replacement 都保留，且
独立 reviewer 必须判定其合同满足。无法证明未启动模型调用时按已消费计数并停止。

Screen 报告必须证明：恰好 40 个预注册 slot，至多 40 次模型调用，trial/evidence-root/Receipt/permit/
execution-ledger attempt 一一对应，arm-specific oracle input/exclusion/decision/threshold digests 未漂移，
所有派生计数守恒，无 active worker，source/runtime/route/host/Authority/risk-acceptance digests 全程不漂移。
独立 reviewer 复算 ledger、报告和 receipts 后才可给 Screen shadow verdict，并永久 close Screen phase。

## 11. 代码与提交边界

Task 1–8 每个任务遵循 RED→GREEN→focused regression→full Stage-D GREEN→独立 review→单独提交；review 发现的 Critical、
Important 必须在进入下一任务前修复并复审。Minor 默认登记并后置，只有当 Minor 影响 admission、证据
完整性、secret boundary、replay、调用上限或 claim truthfulness 时升级为 Important，当前任务内修复。

Task 1–4 依次建立 global external-execution lock + dormant execution ledger/evidence、Formal hard deny、operator risk record、arm-specific
schedule decision contract；Task 5–8 才建立 dormant e4 parser/validator/integration，且 live lock 始终保持。
Task 8.5 建立 local-only authority-backed active-state/monotonic-anchor 协议及负测；不调用真实 Authority，
不向部署路径发布 active state，不对真实 generation 执行 release。Task 8.6 仅在 Task 8.5 fix-loop breaker
之后替换失效的权威摘要 gate：先完成本 docs-only design/plan 并取得独立 `0/0/0` review，之后才可另行实施
固定 source closure 与 isolated launcher，再取得 implementation `0/0/0` review。Task 9 冻结 schedule 并记录
已 review 的 Task 8.6 baseline source-closure commit/launcher digest，再以最后一次源码编辑切换 live schema/
validators 到 e4；10 个 immutable closure owners 必须 zero diff，3 个 selector owners 只允许 exact reviewed
Task 9 patch，authority lock 仍拒绝。source switch 后必须从 final source tree 重新计算 13-path post-switch digest 和
source/runtime/materials/readiness/manifest/Test Receipt 等全部派生摘要，摘要 fixture/record 位于 runtime closure
外，再运行完整 suite、compile 和 validators。独立 reviewer 只接受包含这些 post-switch 摘要的 Task 9 commit，
不接受 pre-switch tree 或摘要。派生摘要绑定的是 commit 中 runtime/source closure 的 bytes；Task 9 提交后
reviewer 必须从 commit tree 再算并与 working-tree 生成值逐项相等，避免用 self-referential commit hash 代替
closure digest。Task 9 是最后一次 runtime freeze；Task 12 才是部署态 authority release。Task 10 以后：

- runtime、runtime tests、starter-pack 与 benchmark 全部只读；
- evidence/root-state 提交不能夹带源码；
- push、host、Authority、Canary、Screen admission、Screen execution 均为不同外部动作和 review gate；
- 每个外部阶段只允许执行其任务明确列出的动作，前一阶段通过不推导后一阶段授权。

Task 0 只允许本设计、配套 implementation plan、根三文件、非当前 authority 的历史归档
`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md` 与 ignored SDD report；不允许修改 runtime、
starter、benchmark 或 evidence JSON，也不允许任何外部动作。

## 12. 用户/运维唯一不可代理材料

自动化可以生成非机密草案、验证 schema/digest、运行 fake-upstream 测试并准备命令，但不能替代以下
用户/运维输入：

1. 每个外部动作的明确授权：push、host/root 部署与 Authority 操作、Canary、Screen admission/permit、
   Screen40，彼此独立；
2. exact remote 与 branch/ref 目标，以及 pushed commit 的远端 review 结论；
3. 真实 host 上由 owner/root 产生的 deployment、bounded Home、CLI/config/resource、network guard 与
   Completion Authority evidence；凭据本身不得进入仓库或交给文档代理；
4. short-lived operator risk acceptance 的 collector/operator/reviewer identity、approved acquisition method、
   raw non-secret artifact digest、typed acquisition/review records 和 `accept-risk` verdict；backend/epoch
   unavailable，不能由代理补写 freshness 或 backend identity；
5. Canary 和 Screen 的一次性明确执行授权、实际非机密结果及独立 Screen reviewer verdict；
6. 若未来进入 Formal/M2/probation，必须另给真实业务项目路径、业务任务/样本边界、owner、回滚标准与
   Deployment Experiment Protocol。当前这些材料全部不存在。

## 13. 停止条件

任一条件成立立即停止，且不自动重试或推进：

- 任何 schema、Generation、phase、source/runtime/route/host/Authority digest 不一致；
- e3 对象进入 e4 live admission，或 historical parser 被用作 live validator；
- evidence root 不唯一、不安全、已存在或 Receipt v3 不可完整持久化；
- operator risk acceptance 过期、身份/方法/raw artifact/review 不闭合，或被表述为 provider freshness/identity；
- execution ledger reservation/commit/recovery 不原子、attempt/call 计数混淆、per-slot 两 attempt/一 replacement
  或 Screen 40/Generation 41 counted-call cap 无法证明、phase 已 closed 或试图跨 permit/restart 重开；
- 任一 public/CLI/operator Formal 入口到达 permit consumption、ledger reservation 或 `Popen`；
- Task 8.5 接触真实 Authority、发布 active state、release e4，production API 接受 caller Authority/head/
  `test_only`，proposed core 接受 raw before bytes/object/tree、任一 raw-before/head-bearing nested field/value、
  Authority head/token/final self/final bytes，before-bytes digest 不是 sibling raw bytes 的重算结果，prepare 未将
  独立 expected-previous 参数与 core digest 持久绑定或未保留唯一 next head，commit 生成/替换 head 或修改
  final bytes，或五窗口 transaction/crash recovery 未闭合；
- Task 8.6 docs review 或 implementation review 非 `0/0/0`，owner closure 不是 exact ordered 13 paths，canonical
  schema/JSON/Linux shell+interpreter target/CPython 3.12 binding 漂移，digest branch 执行任何 project init/import/
  pyc，descriptor-relative nofollow/nonblock/cloexec regular-file/single-link/complete-read/full ancestor+leaf identity
  任一失败，launcher 接受参数、未通过 inherited root/CLI/interpreter descriptors 使用 `-I -S`、信任任一
  `PYTHON*`/cwd/ambient `tools`，或 reflection/manifest 仍被当作权威；
- Task 9 source-qualified tree 改变任一 10 immutable owner，3 selectors 超出 exact reviewed patch，baseline commit/
  digest、selector diff digest、post-switch digest 任一缺失/不可独立重算，误要求 baseline 与 post-switch digest
  相等，或 authority lock 改变，
  或把 source eligibility 解释为 release/permit；
- Task 12 anchor 未绑定 exact pushed commit/source/runtime、lock revision/self digest、schedule/ledger header，
  Authority unavailable/stale/rollback/replay，或试图 release e3/创建第二 allowlist；
- Task 13/15 任一 earliest seam 未调用固定 production verifier，或 ledger reserve/start/commit/close 未执行
  frozen Authority prepare/commit/local-publish transaction 并推进 current head；
- 缺少该阶段明确用户授权，permit 不存在/失效/已消费，或调用/时间上限无法强制；
- Canary 非 PASS：e4 terminal，Screen 不得开始；
- Screen 任一调用无法归因、计数不守恒、超过 40，或出现未预注册 adaptive retry；
- Task 9 后 runtime 发生任何变化；
- 独立 reviewer 给出 unresolved Critical/Important；
- Task 15 review 完成，无论结果均 STOP，不进入 Formal。

## 14. 验收标准

设计实施完成的本地标准是：e4 live validator only、e3 historical-only/readiness-v2 historical parser、
Receipt v3/per-trial root、global external-execution lock、persistent execution ledger、Formal mechanical hard deny、Canary/Screen authorization
和 operator risk acceptance 均有正负 TDD 覆盖；Task 8.5 的 local authority-backed anchor/active-state 协议覆盖
null/same-UID/caller Authority/head/duck/subclass/fake、`test_only` production rejection、stale/全量本地 rollback/
old-head replay、core raw-before bytes/object/tree 注入、nested head field/value smuggling、raw-before digest drift、
prepare tuple/final-candidate binding、五个 core/prepare/final-bytes/commit/local-publish crash windows、
reserved-head/token drift、
e3-release/second-allowlist/exact before+after binding
负例；完整 Stage-D 测试、compileall、traceability、active migration、
repository self-check、diff check 与 benchmark immutable check 通过；最终 candidate 被 Task 9 冻结且
随后无 runtime delta。Task 8.6 还必须覆盖真实 `sitecustomize`/ambient regular `tools`、excluded
`ghb_phase1b/__init__.py`/`generation_contract.py`/poisoned pyc markers、nested global constant owner mutation、
symlink/hardlink/FIFO timeout/short-read、ancestor/root/parent/leaf rename/replace、interpreter symlink/target drift、
extra args、不同 cwd/env/hashseed、independent canonical recompute、no side effects，并证明 e3/e4 locked；只有
docs review 与 implementation review 依次达到
`0/0/0`，Task 9 才可重启。Task 9 review 只绑定 post-source-switch commit；其派生摘要均从该 tree 重算，摘要
fixture 不进入 runtime closure，且 authority lock 仍拒绝 e4。

本轮外部终点的标准是：exact frozen e4 在各自独立授权下完成 1 Canary 和至多 40 Screen calls，
Screen 证据被独立复核，随后记录 mandatory STOP。没有实际执行及证据前，任何文档不得把对应状态
写成 PASS。
