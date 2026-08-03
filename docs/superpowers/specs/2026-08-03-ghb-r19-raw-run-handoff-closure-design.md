# GHB r19 Raw-Run Handoff Closure 规格

## 状态与范围

本规格是 r18 `INCONCLUSIVE` 之后的唯一 successor 方向。r18 的
reservation、handoff、source、evidence、repack 和 review report 全部保持
immutable，不得补写、重打包或作为 r19 的正式输出。

r19 只修复 **独立 global-M0 reviewer 无法读取原始 Run/Run Manifest** 的证据闭包问题：

* 不修改 `experiments/generic-harness-benchmark/`；
* 不改变 g10 benchmark、Schema、Predicate、Crosswalk 或 Gate 语义；
* 不调用模型、不运行 Phase 1B、不签发 Attestation；
* 仍使用 `suite_generation=ghb-calibration-v2-g10`，`r19` 仅表示新的 Stage-C handoff attempt；
* 所有新输出使用 `-r19` 路径，不能复用 r18/r16 输出目录作为发布目标。

## 根因

r18 的 `PreparedInputs.state_root` 和 `report_root` 指向 reservation-local 的
summary-only `validated-inputs`，其中只保留生成索引和三个报告文件。虽然原始
state root 仍包含 167 slot 的 Run/Run Manifest 文件，但这些文件没有进入
Stage-C archive 的 `formal/state`，因此独立 reviewer 只能检查 archive/repack
完整性，不能执行 `verify-phase1a-v2` 或重算 inclusion/replacement。

## 目标证据闭包

r19 的 Stage-C handoff 必须包含以下可读、可重建且 descriptor-bound 的逻辑根：

```text
formal/state/             # 完整 raw state snapshot：generation index、run index、run artifact、reservation/lock
formal/report/            # producer、verifier、phase1a report 和 report binding
formal/runtime-bundle/    # r16 runtime closure snapshot
formal/evidence/          # evidence manifest 及四个摘要 artifact
source/                   # source bundle 与 source manifest
results/                  # pre-I2 blocked result
review/                   # review profile 与 instructions
```

`formal/state` 和 `formal/report` 必须是 reservation-local 的完整快照，不得让
public builder 直接读取外部 `.agent-state` 路径。快照复制必须：

* 使用 descriptor-relative、no-follow、regular-file-only 读取；
* 拒绝 symlink、hardlink、special file、owner/mode drift、TOCTOU；
* 保留 canonical bytes 和 `0600` file mode、`0700` directory mode；
* 对源目录和每个 leaf 做前后身份复核；
* 在 `StageCHandoffInputs` 构造前完成并绑定 snapshot digest。

## 机械合同

### Raw state inventory

* `state-r19` 必须包含原始 r16 state root 的全部 regular files；
* 每个文件名必须是单一 basename，且不能包含 `/`、`..`、NUL；
* `generation--*--index.json` 必须恰好一个；
* `run--*--index.json`、`run--*--artifact--*.json`、`run--*--reservation.json`
  必须逐字节复制；
* 不允许通过摘要或 count 替代 raw bytes；
* snapshot 的 canonical inventory digest 必须写入 r19 run report。

### Report inventory

`reports-r19` 必须至少包含：

```text
producer.stdout.json
verifier.stdout.json
phase1a-hardening-report.json
r16-report-binding-check.json
```

报告文件必须保持 `0600`，并由 independent reviewer 从 handoff archive 重新读取；
不能只使用 `.agent-state` 外部路径。

### Reviewer acceptance

独立 reviewer 在新鲜 `0700` 解包目录中必须能够：

1. 从 `formal/state` 和 `formal/report` 重建 `verify-phase1a-v2` 所需的 state/report roots；
2. 独立读取 8 个 task 的 raw Run/Run Manifest；
3. 独立执行 tamper、replacement、candidate/infra 和 A/B checks；
4. 仅在全量重算 PASS 且无 Critical/High finding 时生成新的 local-unsigned review record；
5. 在任何其他结果下保持 `global_m0_independent_established=false`、
   `attestation_allowed=false`、`phase1b_ready=false`。

## 非目标

本 successor 不实现：

* 新的 benchmark task；
* model trial；
* Counterfactual Replay；
* Evolver、Repair、Promotion、Probation；
* SQLite/Observability 平台；
* Attestation publisher；
* `verify-global-m0-v2` gate；
* 对 r18 证据进行任何回填或覆写。

## 退出条件

* r18 review report 保持 `INCONCLUSIVE` 且 hash 不再变化；
* r19 TDD 测试证明 raw state/report 全量快照、拒绝 symlink/hardlink/special/TOCTOU；
* fresh zero-model Stage-C A/B archive/repack 完成；
* r19 handoff archive 的 `formal/state` 至少包含 167 slot 对应的 raw Run/Run Manifest；
* 独立 reviewer 能从 archive 离线重建 Verifier B 输入；
* 无论 reviewer 结果如何，不自动授权 M0、Attestation 或 Phase 1B。
