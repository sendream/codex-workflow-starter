# GHB Stage D pre-live review handoff

## Review scope

请对 `ghb-calibration-v2-g10` Stage D 的 pre-live 边界进行独立代码审查。当前冻结审查
Head 为 `2912deea4b6a9b584ce7f0e84b826bc357ac8892`（`docs(ghb): refresh prelive review for permit integrity`），审查对象从实现提交
`b98e75b` 开始，包含截至该 Head 的所有 Stage-D-only projection、case-contract、Host
executor、evaluator、coordinator wiring 以及根状态/文档变更；冻结的 G10/r21
benchmark runtime、Runner、Authority、Schema、raw state/report 和 handoff 不得被修改或
作为本次 Stage D 代码的替代证据。

本次不是 M1 审核，也没有模型调用。目标是确认：在任何 live authorization 之前，Stage D
不会把占位输入、进程退出码或 fake adapter 结果误报成真实 Harness sensitivity。

## Independently inspect

1. `tools/ghb_phase1b/projection.py`
   - 是否只通过冻结 G10 Authority 的 `candidate_public_input_view` 和
     `candidate_treatment_view` 生成输入；
   - Candidate payload 是否不含 `case_id`、Arm、`known_good/known_bad`、`vector_kind`、
     `variant`、Hidden Oracle、`.agent-state`；
   - 四 Case bundle 是否保持 Public Spec 顺序，Case/Arm 身份是否仅留在 Host metadata。
2. `tools/ghb_phase1b/coordinator.py`
   - 缺失 Projection factory 是否在任何 adapter 调用前 fail-closed；
   - 缺失独立 Host/Oracle `evaluation_factory` 是否同样 fail-closed；
   - Trial judgment 是否来自 `TrialEvaluation`，而不是由 `return_code` 推断；
   - ledger 是否记录实际 Candidate input digest、执行事实和评估字段。
3. `tools/ghb_phase1b/case_contract.py`
   - `stage-d-candidate-output-v1` 是否强制四个有序、无标签结果；重复 key、尾随 JSON、
     Hidden/Arm/Case 标签是否 fail-closed；
   - `stage-d-host-facts-v1` 是否强制 Host 来源、RPC/Broker 分别所需事实以及由原始字段
     重算 digest，是否拒绝 Candidate/Runner/派生 status 自证。
4. `tools/ghb_phase1b/case_runner.py`
   - 是否只按固定 ordinal 配对四个结果；Case/Arm 身份是否保持 Host-only；
   - 每个 Case 是否使用独立目录，失败是否停止后续 Case 并保留证据；
   - Host facts 是否重新经过 channel-specific 合同校验。
5. `tools/ghb_phase1b/executors.py`
   - K-O04 是否只接受 Candidate operation plan，并由 Host-owned atomic publisher
     生成 observation/events，而非接受 Candidate 自报事实；
   - Broker 是否每个 Case 新建 socket/Host Broker，是否 deny-by-default，request/
     response/event/workspace facts 是否由 Host 重算；
   - 当前零模型 projection 已覆盖 K-O01/K-O02/K-O03/K-C01/K-C02/K-C03/K-C04；K-C04
     只有在调用方显式提供 stdout/stderr 时才评估，缺失应 fail-closed；
   - 不支持的 task/channel 组合是否 fail-closed，是否没有把 Host facts 直接当作 Trial
     judgment 或 M1 证据。
   - 严格 Candidate JSON 解析产生的 tuple/MappingProxy 嵌套值是否在进入冻结 Host/RPC
     原语前被安全规范化；O03/C01/C03/C04 是否覆盖对应回归。
6. `tools/ghb_phase1b/evaluator.py`
   - 是否只加载 active G10 I1 Independent Oracle；
   - 是否只比较 Host observation，拒绝 Candidate 自报 `oracle_pass`/status；
   - 是否对未知任务、未知 Case、未知 Predicate fail-closed。
7. `tools/ghb_phase1b/g10_wiring.py`
   - 是否只通过显式 factory 注入 coordinator；Candidate output 是否先经过四 Case 无标签协议，
     再进入 fresh Host executor 和 I1 evaluator；Malformed output 是否保持 inconclusive；
   - 该模块只允许 fake/authorized adapter 注入，不自行选择模型、Endpoint 或 live authorization。
   - `AgentRun.failure_domain` 是否先于 Oracle 结果处理：candidate 域保留负结果，
     infra/host/provider/unknown 域不能被误判为通过。
   - 是否从 Adapter workspace 生成 Host-owned bounded Workspace Snapshot，写入 Trial
     artifact，并将 digest/disposition/容量元数据纳入 `TrialEvaluation`/ledger；missing、
     unsafe、truncated 不得被解释为 pass。
8. `tools/ghb_phase1b/adapter.py`、`schedule.py`、`manifest.py`、`preflight.py`
   - no-shell、进程组清理、环境白名单、token measured/unavailable 和 40/120 schedule；
   - Stage C digest binding、source-closure 检查和 `phase1b_not_authorized` fail-closed。
9. `tools/ghb_phase1b/live_boundary.py`
   - live authorization packet、Stage-D manifest、冻结 source closure 与实际 adapter argv 是否严格绑定；
   - 缺失或漂移是否在任何 live process 启动前 fail-closed；
   - `LiveRunPermit` 是否只能由显式 authorization、source check 和 read-only preflight 共同产生；
   - 该检查是否保持无副作用，不把 fake coordinator 结果提升为 M1。
10. 根状态和 SAP
   - 是否仍明确 `Phase1B=blocked`、`M1=unsupported`、没有真实模型调用；
   - 是否没有把 local-unsigned M0/Attestation 外推为生产资格。
11. Stage-D remediation
   - 缺失 Projection/Evaluation 或未获 permit 时，output/channel/trial 目录是否保持不存在；
   - Screen report 是否绑定 manifest、schedule、ledger、source 和 authorization digest，Formal 是否拒绝旧/篡改 Screen；
   - adapter 输出上限是否在读取过程中生效并终止进程组，而不是先完整缓存后截断；
   - workspace materialization 是否拒绝绝对路径、双斜线路径和 `.`/`..` 逃逸。
12. Final hardening
   - `ZeroModelFakeAdapter` 是否为不可继承、无回调/委托的精确测试 seam，duck-typed wrapper 和子类不得执行 live command；
   - `AuthorizedCommandAdapter`/`CommandAdapter` 是否封存且每次运行复核 delegate argv 与 permit；
   - permit 是否绑定 Stage-D runtime source digest，并在 Screen/Formal 每次使用时重新核验；
   - stdin 写入是否服从同一 deadline；目标退出后 fork/setsid 的脱离后代是否由 Linux subreaper 回收；无 `/proc` 或 subreaper 能力时是否 fail-closed；
   - Stage-D source closure 中 symlink/hardlink 是否 fail-closed。
   - live authorization 是否固定空环境白名单；任何未声明环境变量必须在 adapter 构造前拒绝。

## Required adversarial checks

独立 reviewer 至少应验证：

* 删除 Projection factory 不产生任何 adapter call、trial directory 或 model state；
* 删除 Evaluation factory 不产生任何 adapter call；
* fake adapter 返回 `return_code=0` 但 Evaluation 为 `fail` 时，Trial 不得通过；
* fake adapter 返回非零但 Evaluation 为 `inconclusive` 时，结果保持 inconclusive，不能
  被强制改写为 `infra_invalid`；
* Projection bytes 改变时 ledger digest 改变；
* Projection payload 中注入任意比较标签、Hidden Oracle 或 `.agent-state` 时，输入合同
  拒绝或不进入 Candidate bytes；
* Screen 通过后 Formal 仍不得超过预注册 120 次；
* 运行 Stage D fake tests 不触发网络、模型或旧 Attestation sink 写入。
* 直接把真实 `CommandAdapter` 传给 `run_screen`/`run_formal` 必须 fail-closed；只有授权包装器可执行。
* Screen ledger 缺失、记录数漂移、manifest/source/authorization digest 漂移时 Formal 必须零调用退出。
* 即使重写 Screen report/ledger digest，Formal 也必须从 ledger outcome 重新派生 Screen gate。
* 伪造 permit 形状或字段不能构造 `AuthorizedCommandAdapter`，也不能绕过 source/preflight/authorization 检查。
* 已签发 permit 的嵌套 boundary 字段不可变，修改 `approved_argv` 等字段必须失败而不能保持原 digest。
* `ZeroModelFakeAdapter` 的子类或包装真实 `CommandAdapter` 必须在 coordinator 入口被拒绝。
* Stage-D runtime 任一摘要变化后，复用旧 permit 的 Screen/Formal 必须在任何 adapter call 前失败。
* 大于 pipe buffer 的 prompt 在不读 stdin 的 child 下必须按 deadline 返回 candidate timeout。
* child fork 后 `setsid` 并延迟写 workspace 的后代，在正常返回和 timeout 后都不得留下写入或残留进程。
* authorized live adapter 传入 `SECRET` 等未声明环境变量时必须 fail-closed。

## Evidence boundary

当前本地验证：

```text
Stage D tests: 100/100
Python compile: pass
workflow self-check: pass
frozen G10 runtime source-closure check: pass
model calls: 0
Phase 1B: blocked
M1: unsupported
```

这些结果只证明 pre-live 实现边界，不证明：

* Public Case 的实际 model-task 交互已实现；
* 已获得真实 live authorization 并启动模型；
* Screen/Formal 的真实 Trial 已完成并形成 M1；
* Screen/Formal 已运行；
* M1、M2、Probation 或生产安全成立。

## Latest independent pre-live review

隔离 reviewer 已对精确 Head `2912deea4b6a9b584ce7f0e84b826bc357ac8892` 使用独立
`git archive` 临时树复核，结论为 `PASS`，范围仅限 pre-live boundary。复核通过
100/100 tests、compile、frozen G10 closure、`/proc` 缺失时启动前 fail-closed、Linux
child-subreaper 的正常/timeout fork+setsid 后代回收、20 MiB stdin deadline、严格 fake/live
adapter、permit/argv/空环境白名单/Stage-D source digest 绑定。该复核未运行模型，未签发
M1、Attestation 或 Phase 1B，也未证明真实 Screen/Formal、模型效果或生产安全。

## Reviewer output

请返回：

* `PASS`：仅表示 pre-live boundary 无阻断问题，可继续冻结 RPC/Broker executor plan；
* `FAIL`：列出最小修复和是否需要 successor generation；
* `INCONCLUSIVE`：列出缺失的源码/工件和不能外推的主张。

无论结果如何，除非用户另行提供完整 live authorization（executable/argv、model、endpoint、
Provider Epoch、configuration/resource/token 合同），都不得运行真实模型。
