# Progress

## Current Status
- 当前阶段：已完成
- 最后更新时间：2026-04-22
- 当前 owner：Codex
- 当前负责事项：工作流完善收口
- Graphify：真实项目 `enabled-fresh`，覆盖 `registration-backend/src` 和 `ruoyi-web-src/src`

## Summary
已补齐 full profile 自动化验收、Graphify 受控生成和方案目录 Git 管理。真实项目图谱只标记后端与前端代码已覆盖，`db-migrate` 明确不纳入 Graphify 覆盖。

## Completed
- [x] 新增 starter pack `profiles/full`
- [x] 新增 full profile 专用 `verify-workflow-smoke.sh`
- [x] 更新 starter pack README 和 apply 脚本 profile 支持
- [x] Graphify wrapper 增加 unsupported source root 预检
- [x] Graphify wrapper 生成项目根聚合索引报告
- [x] 真实项目运行 Graphify `--yes registration-backend/src ruoyi-web-src/src`
- [x] 真实项目更新 Graphify 状态为 `enabled-fresh`
- [x] 方案目录初始化 Git 并提交当前资产

## Validation

### 已验证
- 命令 / 测试：`starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 规则通过

- 命令 / 测试：`starter-pack/scripts/apply-starter-pack.sh --project-dir /tmp/codex-starter-full-test --profile full`
- 结果：full profile 可落地到新目录
- 结论：profile overlay 可用

- 命令 / 测试：`/tmp/codex-starter-full-test/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：full profile hooks/dirty/Graphify 边界通过

- 命令 / 测试：真实项目 `sh .agents/scripts/verify-workflow-smoke.sh`
- 结果：`Workflow smoke passed.`
- 结论：真实项目工作流规则通过

- 命令 / 测试：真实项目 `.agents/scripts/graphify-refresh.sh --dry-run db-migrate`
- 结果：拒绝并输出 `source root has no supported code files`
- 结论：未把无支持代码文件的目录纳入图谱

- 命令 / 测试：`git status --short`
- 结果：空输出
- 结论：方案目录已提交到干净状态

### 未验证
- 内容：Graphify 报告语义是否覆盖所有业务意图
- 原因：本次只验证图谱生成、索引和工作流边界，不做业务语义审计
- 风险：复杂业务判断仍需结合源码、需求和测试

## Handoff
- 当前阶段：已完成
- 已完成：starter full profile、Graphify 真实启用、方案目录 Git 初始化、最终 smoke
- 正在做：无
- 下一步：后续新项目优先 dry-run 应用 full profile；真实项目复杂跨模块任务先读 `graphify-out/GRAPH_REPORT.md`
- 必须先读的文件：`starter-pack/README.md`、`starter-pack/profiles/full/README.md`、真实项目 `.agents/references/project-conventions.md`
- 当前最大风险：不要把 Graphify 当成唯一事实来源；它只是结构理解加速层
