# Task 1 Fix Report — r14 Active Authority Alignment

## 修改内容

- `task_plan.md`：将 r11/r12/r13 的遗留执行序列明确标记为
  `Historical / Superseded`；当前唯一允许的操作序列改为八个 fresh r14 roots，且
  明确禁止复用或继续 r10–r13 roots。当前 r14 状态补齐
  `phase1b_readiness=blocked`，并将文末 Next Action 改为 Task 1 修复复审后的
  r14 TDD 预检与契约测试。
- `findings.md`：将仍称为当前的 r13 序列改为 Historical / Superseded；当前步骤
  仅保留 fresh r14 序列。当前阻塞状态补齐
  `phase1b_readiness=blocked`，并明确 r10–r13 不得承接下游权限。
- `progress.md`：Next Action 不再称“提交 r14 规格后”，而是指向 Task 1 修复复审后的
  fresh-r14 TDD 预检与契约测试，再进入 zero-model formal freeze。

## 验证

执行：

```text
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
```

输出：`status: pass`；三份根状态文档均为
`20260802-ghb-g10-attestation-authority-repair-task74-r14-suite-contract-recovery`，
所有检查无 errors。

执行：

```text
git diff --check
```

输出：RC=0，无 whitespace error。

## 风险

- 本次仅修复根状态文档的活动权限表达，未运行 r14 TDD、预检或 formal freeze，未改变
  benchmark、脚本、schema、测试或 starter pack。
- r14 仍为 planned；`global_m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_ready=false` 与
  `phase1b_readiness=blocked` 均保持不变。
