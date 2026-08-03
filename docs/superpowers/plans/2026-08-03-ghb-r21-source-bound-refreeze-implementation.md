# GHB r21 Source-Bound Refreeze 实施计划

> 目标：在不修改 G10 benchmark 的前提下，生成一套所有工件均绑定同一正式源码提交的
> fresh zero-model handoff，解决 r20 raw runtime/source binding drift。完成后只送独立
> Global-M0 reviewer，不能自动建立 M0、签发 Attestation 或启动 Phase 1B。

## 全局约束

* r20/task68 所有根和报告 immutable；r21 使用全新 `-r21` roots。
* 本次 fresh roots 统一使用 `.agent-state/experiments/ghb-calibration-v2-g10-task75-*-r21`；
  task68 既有 `*-r21` 目录属于历史尝试，必须显式拒绝。
* 不修改 `experiments/generic-harness-benchmark/`；相对
  `021ed4e0196d7149084f905453fae443510cf14e` 的 benchmark diff 必须为零。
* 不运行模型、Task70、`verify-global-m0-v2`、Attestation publisher 或 Phase 1B。
* 所有失败均 fail-closed，失败 reservation 不得 retry、补写或成为 successor 输入。
* r21 report 固定 `model_call_count=0`、M0/Attestation/Phase 1B false/blocked。
* 只允许 descriptor-relative、regular-file-only、no-follow、TOCTOU-safe 的快照复制。

## Task 0：冻结 r20 并声明 r21 authority

- [ ] 创建 r21 operator authorization，绑定正式 implementation commit、source bundle、
      fresh roots、r20 reviewer report digest 和 no-downstream-authorization scope。
- [ ] P0：one-shot 使用 `O_EXCL`/原子 mkdir reservation lock，状态机固定为
      `authorized → claimed → running → finalized|failed`；同一 authorization/root 只能消费一次。
- [ ] RED：任一 r20 path、已存在的 r21 root、旧 runtime binding 或混合 generation 都拒绝。
- [ ] GREEN：授权记录 canonical、0600、one-shot，且只允许 r21 路径。
- [ ] 更新根三文件，active task 切换为 `20260803-ghb-g10-source-bound-refreeze-r21`。

## Task 1：为 runtime/source closure 写 TDD

- [ ] RED：runtime binding 使用 `dd11231…`、未绑定 source bundle、launcher/依赖字节漂移、
      live-worktree import 或缺失 inventory 时必须失败。
- [ ] RED：runtime、state、report 的 implementation commit 不一致时必须失败。
- [ ] P0 GREEN：从 fresh source bundle 解出的 checkout 产生唯一 runtime closure digest、可见文件
      inventory、环境/FD/launcher 摘要和 source commit；Stage-C 必须实际从该 closure 执行，
      禁止 live-worktree import、host Python 或未声明 `PYTHONPATH`。
- [ ] P0：执行前后重验 closure，runtime bundle、launcher argv/cwd/clearenv/FD/依赖摘要任一漂移
      即 fail-closed。
- [ ] 为缺失 runtime leaf、额外可执行文件、环境漂移、依赖 digest 漂移增加反例。

## Task 2：从同一 checkout 生成 fresh raw state/report

- [ ] 在 source-bound checkout 上执行一次 zero-model Stage-C；不读取 task68/r20 raw roots。
- [ ] P0：从精确 `021ed4…` 在本次 task75/source root fresh 创建 source bundle，执行
      `git bundle verify`、HEAD/ref/base 复核并绑定 bundle digest；不得默认复制 r20/task74 source bytes。
- [ ] 将全部 raw Run、Run Manifest、generation index 和报告复制到 reservation-local roots；
      不允许 summary-only substitution。
- [ ] P0：每个 Run/Run Manifest 必须含 reservation id、source bundle digest、implementation commit、
      runtime closure digest、generator/launcher digest；Verifier B 逐 leaf 重算，不能信 report 字段。
- [ ] 记录 state/report snapshot digest、file count、implementation commit 和 runtime digest。
- [ ] RED/GREEN 覆盖 missing leaf、symlink/hardlink/special file、TOCTOU、extra file 和
      mixed source commit。

## Task 3：绑定 Producer A / Verifier B / handoff

- [ ] A/B 只能从 r21 reservation-local state/report/runtime/source roots 读取。
- [ ] 在任何 archive open 前重验 source/runtime/report binding；不接受 live Git lookup。
- [ ] 生成 evidence manifest、source bundle、handoff archive、repack-a、repack-b。
- [ ] 要求 archive 中 `formal/state` 含 167 个 raw Run/Run Manifest；A/B/repack bytes 精确一致。
- [ ] P0：handoff/review package 包含 operator authorization digest、fresh-root exact allowlist、
      source/runtime/report/evidence/repack A/B canonical manifests；对 archive path entry 和内容做
      r20/task68/旧 binding 检查。
- [ ] 验证 archive 中没有 r20/task68 path、旧 implementation commit 或未声明文件。

## Task 4：本地 non-authorizing closure

- [ ] 运行 Verifier-B/CLI 的 zero-model rebuild，并核对 8 tasks、167 runs、40 generated、64
      adversarial、63 mutation rows、95 vectors、0 model calls。
- [ ] 对缺失、重复、追加、gzip、report、source、runtime binding 做拒绝测试。
- [ ] 仅记录 local closure；不生成 M0 review record、Attestation 或 Phase 1B 状态。

## Task 5：提交独立 Global-M0 review handoff

- [ ] 生成 review request，附 r21 archive/source/report/runtime digests、精确 CLI 和 fresh-root
      要求。
- [ ] 审核者必须独立读取 raw roots、重建 Verifier-B、执行 tamper/replacement/mutation，
      不接受项目方 pass/status 作为证明。
- [ ] 审核结果若为 INCONCLUSIVE/FAIL，保持全部下游 false/blocked；只有明确 PASS 才进入下一
      个“建立 M0”任务。

## 验证命令

```bash
git diff --check
git diff --exit-code 021ed4e0196d7149084f905453fae443510cf14e -- \
  experiments/generic-harness-benchmark
python3 -m py_compile <r21 operator sources>
bash -n <r21 entry script>
```

计划完成的定义不是“本地报告显示 pass”，而是独立 reviewer 能从 r21 handoff 离线重建全部
证据，且确认所有 runtime/state/report/handoff bytes 绑定同一个正式源码提交。
