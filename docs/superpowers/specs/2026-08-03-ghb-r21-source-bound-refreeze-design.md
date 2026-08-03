# GHB r21 Source-Bound Refreeze 规格

## 状态与范围

本规格是 r20 Global-M0 独立复核 `INCONCLUSIVE/BLOCK` 后的唯一 successor
方向。r20 archive、source bundle、raw state、raw runtime、report、evidence、repack
和 reviewer report 全部保持 immutable；不得在原 generation 或原目录内回填。

r21 是 **operational refreeze attempt**，继续使用冻结的 G10 benchmark
`ghb-calibration-v2-g10` 和正式实现提交：

```text
implementation_commit = 021ed4e0196d7149084f905453fae443510cf14e
```

r21 不改变 benchmark、Schema、Oracle、Predicate、Crosswalk 或 Gate 语义；只重新
生成 source-bound runtime/state/report/evidence/handoff 闭包，并证明每一份运行工件都
来自同一个源码身份。r21 不运行模型、不签发 Attestation、不执行 Phase 1B，也不建立
Global M0。

## 已确认的 r20 问题

独立 reviewer 从 r20 handoff 重建出 8 tasks、167 runs、95 vectors、0 model calls，
但确认：

* r20 handoff/source 要求 `021ed4…`；
* task68 raw runtime binding 写入 `dd11231…`；
* task68 raw state 与 handoff `formal/state` 的文件集合和字节不一致；
* 因此不能把 raw state/runtime 当作 handoff 的同一证据闭包；
* handoff integrity PASS 不能升级为 I2 或 Global M0。

这不是可在 r20 中修改的普通数据错误，而是 generation evidence binding drift；r20
所有根必须保留为历史审计证据，r21 只能使用全新 roots。

## Source-bound 闭包合同

r21 的唯一 implementation authority 是 source bundle 解出的 checkout HEAD。所有
以下对象必须在同一次 fresh reservation 中生成或快照，并绑定同一个
`implementation_commit` 和 source bundle digest：

```text
source bundle
runtime bundle / runtime closure
formal state (all raw Run and Run Manifest bytes)
formal report
evidence manifest
handoff archive
repack-a / repack-b
review package
```

禁止：

* 从 task68 raw runtime/state 复制到 r21；
* 从 r20 handoff 复制任何 formal leaf 作为 r21 结果；
* 运行时从当前工作树 live import，随后再声称使用 source bundle；
* 只绑定 source commit 而不绑定 runtime closure、Python/依赖和 launcher bytes；
* 在 Stage-C 后补写或替换 runtime binding；
* 同一 generation 混用不同 implementation commit 的 raw artifact。

## Fresh-root 与 one-shot 合同

r21 必须使用独立的 `task75/*-r21` reservation、runtime、state、report、evidence、source、
handoff、repack 和 capture roots。已有 task68 的 `*-r21` 历史目录不是本 successor 的输入，
不能因名称相同而复用。入口在创建 reservation 前检查所有目标不存在；任一
中途失败均写入 immutable failure record，不得 retry、补写或复用。

授权消费是原子状态机：`authorized → claimed → running → finalized|failed`。授权文件和
reservation lock 使用 `O_EXCL`/原子 mkdir；同一 authorization、reservation 或 output root
只允许一次 claim。glob、目录名相似或历史状态摘要不能代替 exact allowlist。

正式执行顺序固定为：

1. 从 source bundle 建立 descriptor-bound checkout；
2. 从该 checkout 生成 runtime closure 和 runtime binding；
3. 使用同一 checkout 执行 zero-model Stage-C，生成完整 raw state/report；
4. 由 Producer A、Verifier B 和 handoff builder 只消费 reservation-local roots；
5. A/B/repack 完成后冻结所有 bytes；
6. 独立 reviewer 在新鲜目录离线重建 Verifier-B 和全量 tamper/replacement/mutation。

每个结果必须保持：

```text
model_call_count = 0
global_m0_independent_established = false
attestation_allowed = false
phase1b_ready = false
phase1b_readiness = blocked
```

## r21 退出条件

只有同时满足以下条件，r21 才能交给独立 reviewer：

* runtime binding、source manifest、formal report 的 implementation commit 完全一致；
* runtime closure 的 launcher、Python、依赖、环境和可见文件 inventory 可重建；
* Stage-C 实际从该 runtime closure 执行，执行前后 closure digest、argv/cwd/clearenv/FD
  和依赖 inventory 均一致；禁止 live-worktree/host Python/PYTHONPATH 绕过；
* source bundle 在 task75/source root 从精确 `021ed4…` fresh 创建并通过 bundle verify、HEAD/ref/base
  检查；不默认复用 r20/task74 source bytes；
* formal state 包含全部 167 个 raw Run/Run Manifest，且由本次 r21 reservation 生成；
* 每个 Run/Manifest 可追溯到 reservation、source bundle、implementation、runtime closure 和
  generator/launcher digest；
* report、evidence、handoff、repack A/B 的 canonical bytes 和 source digest 一致；
* handoff archive 不含 r20/task68 raw path；
* local verifier 不接受任何 stale/mixed-generation 输入；
* reviewer 能离线执行 8-task/167-slot/95-vector 复核；
* reviewer PASS 之前不生成 M0 review record、Attestation 或 Phase 1B authorization。

## 非目标

本 successor 不实现：

* 新 benchmark task 或 g11 Schema；
* 模型调用、Fixed-model Sensitivity 或 Phase 1B；
* Counterfactual Replay、Evolver、Repair、Promotion、Probation；
* SQLite、中央 Observatory 或新的追踪平台；
* 对 r20 任何工件进行删除、覆盖、补写或重新解释。
