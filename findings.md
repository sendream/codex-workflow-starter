# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow`
- 任务：继续优化多项目 Codex 工作流 starter pack
- 开始时间：2026-04-22

## Key Findings

### Finding 0
- 时间：2026-04-22
- 来源：流程减重评估
- 位置：`starter-pack/project/AGENTS.md`
- 结论：复杂任务触发条件中“需要 3 步及以上才能完成”偏宽。
- 影响：中等小改动容易误入三文件流程，增加日常开发认知负担。
- 处理：改成“3 个以上阶段，且存在跨模块、需求不清、风险较高或需要 handoff”等复合条件。

### Finding 1
- 时间：2026-04-22
- 来源：`diff` 复核
- 位置：`starter-pack/global/AGENTS.md` 与 `/mnt/d/WSL/codex-home/AGENTS.md`
- 结论：starter 全局模板弱于当前实际全局规则。
- 影响：新项目按 starter 接入时会缺失工程标准、Superpowers plugin 权威来源、Done means 等跨项目铁律。
- 处理：同步 starter 全局模板到当前稳定全局铁律，不引入项目知识。

### Finding 2
- 时间：2026-04-22
- 来源：根目录清单
- 位置：`/home/lsy/code/codex-workflow`
- 结论：方案仓库本身缺少根级 `AGENTS.md`。
- 影响：新会话容易只继承全局规则，误把这里当业务仓库扫描或修改不该动的路径。
- 处理：新增根级 `AGENTS.md`，声明这里是方案工作目录，不是业务仓库。

### Finding 3
- 时间：2026-04-22
- 来源：smoke/eval 复核
- 位置：`starter-pack/project/.agents/evals/`、`starter-pack/profiles/full/project/.agents/evals/`
- 结论：eval cases 主要是人工说明，缺少统一 runner 校验结构。
- 影响：长期迭代中 eval 文档可能退化，smoke 对流程回归的约束不足。
- 处理：新增 `run-workflow-evals.sh`，先做可自动化的结构校验，并由 smoke 调用。

### Finding 3.1
- 时间：2026-04-22
- 来源：反向验证
- 位置：`starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结论：删除 `case-05-handoff-continuation.md` 后，当前 runner 仍然通过。
- 影响：必需 eval case 可能被误删，smoke 仍然给出假阳性。
- 处理：在 runner 中固定必需 case id 列表，缺失即失败。

### Finding 4
- 时间：2026-04-22
- 来源：Graphify stale 脚本复核
- 位置：`starter-pack/project/.agents/scripts/graphify-stale-check.sh`
- 结论：当前 stale 判断主要依赖 `REFRESH_METADATA.md` 文件 mtime。
- 影响：metadata 被复制、恢复或 checkout 后 mtime 可能失真，导致 stale 误判。
- 处理：refresh metadata 增加 source snapshot；stale checker 优先按 snapshot 判断，legacy metadata fallback 到 mtime。

### Finding 5
- 时间：2026-04-22
- 来源：project-context 复核
- 位置：`starter-pack/project/.agents/skills/project-context/SKILL.md`
- 结论：full profile hook smoke 失败会写 `workflow-dirty.flag` / `latest-smoke.log`，但 project-context 当前不读取。
- 影响：hook 已经发现 workflow 资产异常时，下一轮 Codex 可能不知道失败原因。
- 处理：把 `workflow-dirty.flag`、`latest-smoke.log`、`workflow-smoke.last` 纳入 project-context 最小读取顺序。

## Decisions

### Decision 1
- 决策内容：只更新 starter pack 的全局模板，不覆盖当前 Codex Home。
- 原因：用户已要求不破坏现有全局环境；当前 Codex Home 已是较完整版本。
- 备选方案为什么不用：不自动把 starter 反向写入 `/mnt/d/WSL/codex-home`。

### Decision 2
- 决策内容：eval runner 先做结构化自动校验，不伪装成真实 LLM 行为评测。
- 原因：真实 Codex 会话 eval 需要人工或专门 harness；当前最高收益是防止 eval 文件和 smoke 断裂。
- 备选方案为什么不用：不引入复杂自动对话测试框架。

### Decision 3
- 决策内容：Graphify snapshot 只增强 stale 判断，不改变显式 refresh 策略。
- 原因：中大型项目需要图谱可靠性，但自动重建仍会引入耗时和污染。
- 备选方案为什么不用：不接入 Graphify 自动 rebuild hooks。

## Rule candidates
- [x] starter 全局模板应与实际全局跨项目铁律保持语义同步
- [x] 方案仓库根目录必须声明“不是业务仓库”
- [x] eval cases 至少要有自动结构校验
- [x] Graphify stale 判断应优先使用 refresh 时记录的 source snapshot
- [x] 复杂任务触发应使用复合风险条件，不用单纯“3 步”升级
- [x] workflow dirty 状态应进入 project-context 读取入口
- [x] eval runner 必须固定必需 case 列表

### Validation 6
- 命令：临时目录删除 `case-05-handoff-continuation.md` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `missing required eval case: case-05-handoff-continuation.md`
- 结论：必需 eval case 缺失不再被漏掉。

### Validation 7
- 命令：检查 `project-context/SKILL.md` 是否包含 `workflow-dirty.flag` 和 `latest-smoke.log`
- 结果：命中
- 结论：hook smoke 失败或过期可以在下一轮 project-context 中暴露。

### Validation 8
- 命令：检查 `starter-pack/project/AGENTS.md` 是否还包含“需要 3 步及以上才能完成”
- 结果：未命中
- 结论：复杂任务不再只因步骤数升级。

## Validation findings

### Validation 1
- 命令：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 当前规则、Graphify 边界和 eval runner 接入通过。

### Validation 2
- 命令：临时目录执行 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile 叠加后 hooks、dirty checker、stale checker 和 eval runner 能一起工作。

### Validation 3
- 命令：删除临时 eval case 的 `## Expected behavior` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `has Expected behavior` failure
- 结论：eval runner 能捕捉 case 结构退化。

### Validation 4
- 命令：用 fake Graphify 执行 `graphify-refresh.sh --yes src`，再运行 stale checker
- 结果：metadata 含 `Source snapshots`；源码未变更时 fresh；源码变更后 stale 并写入 flag
- 结论：snapshot stale 路径有效。

### Validation 5
- 命令：构造 legacy metadata，不含 `Source snapshots`，metadata mtime 早于源码
- 结果：stale checker 按 fallback mtime 返回 stale
- 结论：旧 metadata 兼容路径仍可用。
