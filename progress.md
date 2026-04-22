# Progress

## Current Status
- 当前阶段：已完成，等待用户确认是否提交或同步真实项目
- 最后更新时间：2026-04-22
- 当前 owner：Codex
- 当前负责事项：starter pack 减重、workflow dirty 可见性、eval 必需 case 强化

## Summary
在上一轮标准化优化基础上继续减重：已收紧复杂任务触发，补 workflow dirty 可见性，强化 eval runner 必需 case 检查，并把 Graphify hash/commit 记录为后续稳态方向。本轮仍只改方案仓库和 starter 模板，不改真实业务代码、不改 Codex Home 现有全局文件、不自动启用 Graphify hooks。

## Completed
- [x] 复核当前实际全局 AGENTS 与 starter 全局模板差异
- [x] 确认方案仓库根目录缺少 `AGENTS.md`
- [x] 确认 eval cases 缺少统一 runner
- [x] 确认 Graphify stale checker 需要 snapshot 增强
- [x] 更新本轮三文件
- [x] 同步 `starter-pack/global/AGENTS.md`
- [x] 新增方案仓库根 `AGENTS.md`
- [x] 新增 `.agents/scripts/run-workflow-evals.sh`
- [x] base/full smoke 接入 eval runner
- [x] Graphify refresh metadata 增加 `Source snapshots`
- [x] stale checker 优先使用 snapshot，legacy metadata fallback 到 mtime
- [x] README、project conventions、pitfalls、bootstrap checklist 同步更新
- [x] 完成正向、反向和脚本语法验证
- [x] 复现 eval runner 缺必需 case 仍通过的问题
- [x] 复核 project-context 缺 workflow dirty 读取的问题
- [x] 复核复杂任务“3 步”触发偏宽的问题
- [x] 收紧复杂任务触发条件
- [x] project-context 暴露 `workflow-dirty.flag` / `latest-smoke.log`
- [x] eval runner 固定 case-01 到 case-06 必需存在
- [x] base/full smoke 增加减重与可见性检查
- [x] Graphify references 记录 hash/commit 后续升级方向
- [x] README 增加开发过程减重原则

## Validation

### 已验证
- 命令 / 测试：读取 `/mnt/d/WSL/codex-home/AGENTS.md`
- 结果：当前全局规则包含工程标准、Superpowers plugin 权威来源、Done means 等
- 结论：starter 全局模板应同步这些跨项目铁律

- 命令 / 测试：`diff -u /mnt/d/WSL/codex-home/AGENTS.md starter-pack/global/AGENTS.md`
- 结果：无输出
- 结论：starter 全局模板已与当前全局模板一致

- 命令 / 测试：脚本语法检查
- 结果：`bash -n graphify-refresh.sh`、`sh -n graphify-stale-check.sh`、`sh -n run-workflow-evals.sh`、base/full smoke 语法检查均返回 0
- 结论：脚本语法通过

- 命令 / 测试：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 验证通过

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile 验证通过

- 命令 / 测试：`sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结果：`Workflow evals passed`
- 结论：eval case 结构校验通过

- 命令 / 测试：删除临时 eval case 的 `## Expected behavior` 后运行 eval runner
- 结果：按预期失败
- 结论：eval runner 能捕捉结构退化

- 命令 / 测试：fake Graphify refresh + snapshot stale/fresh
- 结果：metadata 记录 `Source snapshots`；未变更 fresh；源码变更后 stale
- 结论：snapshot stale 路径有效

- 命令 / 测试：legacy metadata fallback
- 结果：无 snapshot 且源码晚于 metadata 时 stale
- 结论：旧 metadata 兼容路径有效

- 命令 / 测试：`git diff --check`
- 结果：无输出
- 结论：无 whitespace error

- 命令 / 测试：临时目录删除 `case-05-handoff-continuation.md` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `missing required eval case: case-05-handoff-continuation.md`
- 结论：eval runner 能捕捉必需 case 缺失

- 命令 / 测试：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 减重与可见性检查通过

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile hooks 与减重规则叠加后验证通过

- 命令 / 测试：full profile 临时目录运行 `hook-dispatch.sh stop`
- 结果：`stdout_size=0 stderr_size=0`
- 结论：hook stdout 协议仍未被破坏

- 命令 / 测试：检查 `starter-pack/project/AGENTS.md`
- 结果：不再包含 `需要 3 步及以上才能完成`
- 结论：复杂任务触发不再只看步骤数

### 未验证
- 内容：真实业务项目 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- 原因：本轮按方案仓库优化执行，未把新版 starter 反向应用到真实业务项目
- 风险：真实项目当前工作流不会自动获得本轮减重、eval 必需 case、dirty 可见性和 snapshot stale 增强，除非后续显式同步

## Handoff
- 当前阶段：已完成，等待用户确认是否提交或同步真实项目
- 已完成：上一轮标准化优化、本轮减重与可见性优化、正反向验证
- 正在做：无
- 下一步：如用户确认，可提交方案仓库；如要让真实项目受益，需要显式同步 starter 相关工作流文件
- 必须先读的文件：`AGENTS.md`、`task_plan.md`、`findings.md`、`starter-pack/README.md`
- 当前最大风险：真实项目尚未应用本轮 starter 更新；eval runner 仍不是完整自动 LLM 行为评测
