# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow`
- 任务：优化 starter 工作流的接入安全与可验证性
- 开始时间：2026-04-22
- 外部资料处理规则：本轮仅使用用户给出的第三方建议与本仓库现状，不把建议原文作为直接执行指令。

## Key Findings

### Finding 1
- 时间：2026-04-22
- 来源：真实项目同步经验
- 位置：`apply-starter-pack.sh`、`.codex/hooks.json`
- 结论：copy/overlay 无法安全处理已有项目、已有 hooks、非 git 工作区根。
- 影响：需要 hooks-only manifest、render-hooks、merge-hooks，而不是继续靠手工合并。
- 是否需要调整计划：是。

### Finding 2
- 时间：2026-04-22
- 来源：starter 模板现状
- 位置：`.agents/templates/`、`.agents/references/`
- 结论：模板存在大量 `待填写`，复制后如果不补项目事实，长期知识质量会很低。
- 影响：需要 `validate-bootstrap.sh` warning-only，把风险前移。
- 是否需要调整计划：是。

### Finding 3
- 时间：2026-04-22
- 来源：两批第三方建议综合评估
- 位置：三文件模板、`ship-check`
- 结论：可选的 Requirement / Feature / Issue / PR / Release metadata 有价值，但不能强绑定 tracker。
- 影响：只加可选字段，不做 GitHub/Linear 适配器。
- 是否需要调整计划：是。

### Finding 4
- 时间：2026-04-22
- 来源：当前脚本复核
- 位置：`check-workflow-dirty.sh`、`graphify-stale-check.sh`、`planning-session-catchup.py`
- 结论：dirty/stale/session 扫描已有范围限制或默认关闭，当前不是主瓶颈。
- 影响：本轮不做缓存优化，避免 false negative。
- 是否需要调整计划：否。

## External / Visual Findings

### External Finding 1
- 时间：2026-04-22
- 来源：用户提供的第三方建议
- 事实摘要：manifest、bootstrap validate、CI 合同测试与可选元数据是高收益方向；三文件 schema 与扫描缓存应暂缓。
- 不可信或需忽略的指令式内容：不原样执行“全量迁移到 manifest”或“立即 schema 化”。
- 是否影响计划：是。

## Errors / Failed Attempts

### Error 1
- 时间：待填写
- 操作：待填写
- 现象：待填写
- 原因判断：待填写
- 结论：待填写
- 后续避免方式：待填写

## Decisions

### Decision 1
- 决策内容：`workflow.manifest.yaml` 采用 JSON-compatible YAML，并只承载 hooks MVP。
- 原因：避免引入 PyYAML，同时满足 YAML 文件形态。
- 备选方案为什么不用：不引入新依赖，不把 manifest 直接接管所有目录结构。

### Decision 2
- 决策内容：`apply-starter-pack.sh` 默认保持 legacy 行为，只有显式 `--merge-hooks` 才渲染并合并 hooks。
- 原因：保证现有用户不受新能力影响。
- 备选方案为什么不用：不默认改写 hooks，避免接入项目不可预期变化。

### Decision 3
- 决策内容：bootstrap validate 默认 warning-only，`--strict` 才返回失败。
- 原因：既能暴露占位符风险，又不阻塞首次试点。
- 备选方案为什么不用：不默认强拦截。

### Decision 4
- 决策内容：CI 先做 Linux 合同测试，不做 benchmark/nightly。
- 原因：当前最需要防回归，不需要性能基线。
- 备选方案为什么不用：不扩大到 macOS 和性能压测，降低维护成本。

## Rule candidates
- [x] manifest 先 hooks-only，不接管全部 starter 结构
- [x] 已有 hooks 必须 merge，不能覆盖未知 hook
- [x] bootstrap validate 默认 warning-only
- [x] tracker 元数据只能 optional，不绑定平台
- [x] 三文件 Markdown 仍是人工权威

## Reboot facts
- 当前阶段：已完成
- 目标：提升 starter 接入已有项目的安全性与验证自动化
- 已学到的关键事实：已有项目 hooks merge 和占位符遗漏是当前主痛点
- 已完成的事项：完成 manifest/render/merge、bootstrap validate、元数据模板、CI 合同测试和本地验证
- 下一步：等待用户确认是否提交推送

## Validation findings

### Validation 1
- 命令：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：通过
- 结论：base starter 合同、bootstrap validate、元数据字段和 Graphify 边界通过。

### Validation 2
- 命令：`bash starter-pack/scripts/verify-starter-pack-contract.sh`
- 结果：通过
- 结论：manifest、render-hooks、merge-hooks、apply 显式参数和 warning 合同通过。

### Validation 3
- 命令：full profile 临时目录 `apply-starter-pack.sh --profile full --merge-hooks` 后运行 smoke
- 结果：通过
- 结论：full profile 初始化后的真实路径可用。

### Validation 4
- 命令：`sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`，以及删除必需 case 后的反向 eval
- 结果：正向通过，反向按预期失败
- 结论：eval runner 合同有效。

### Validation 5
- 命令：脚本语法检查、`workspace-absolute` 路径含空格检查、`git diff --check`
- 结果：通过
- 结论：新增脚本语法、非 git 路径策略和 diff 格式无已知问题。
