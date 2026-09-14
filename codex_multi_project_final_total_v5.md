# Codex 多项目工作流方案 V5

Status: design overview / canonical index
Runtime authority: none
Default loading: no

本文件只保留设计背景和导航，不是当前授权、任务状态或运行规则。宿主权限与用户授权优先；项目 AGENTS 给出粗路由，Gate Cards 判断实际触发，相关细则解释合同，验证器检查适用证据。以各 owner 的当前内容为准。

## 一句话定稿

低依赖、repo-local、可审计的工作流：普通任务直接定位、实现、适用验证和简短交付；确需复杂状态或接续时使用已有三文件。可选工具和 hooks 按需接入。

## 核心目标

- 低常驻上下文：薄入口、定向查找、按实际触发读取相关片段。
- 低流程税：验证与风险相称，阶段内连续推进，阶段末留下可接续结果。
- 单一任务状态：当前复杂任务由三文件表达；Handoff/Next Action 复用已有位置。
- 真实证据与授权：来源、验证、发布和风险升级按各自合同处理；摘要与工具输出不产生新授权。
- 历史保持冷读：归档、运行产物和保障测试按需读取，不替代当前源码与任务事实。

## Canonical 文件索引

| 目的 | 当前 owner |
|---|---|
| 全局工程原则 | [global/AGENTS.md](starter-pack/global/AGENTS.md) |
| 项目路由、权限、机械委派 | [project/AGENTS.md](starter-pack/project/AGENTS.md) |
| 实际触发与适用规则 | [gate-cards.md](starter-pack/project/.agents/references/workflow/gate-cards.md) |
| 模块导航与旧锚点兼容 | [workflow-details.md](starter-pack/project/.agents/references/workflow-details.md) |
| 验证选择 | [validator-map.md](starter-pack/project/.agents/references/validator-map.md) |
| 项目事实与源码根 | [project-conventions.md](starter-pack/project/.agents/references/project-conventions.md) |
| 工具登记与启用状态 | [tooling-map.md](starter-pack/project/.agents/references/tooling-map.md) |
| 普通代码审查 | [code_review.md](starter-pack/project/code_review.md) |
| Canonical templates：创建或明确迁移时选取 | [templates](starter-pack/project/.agents/templates/) |
| 只读行为场景快照，非状态源 | [role-review-scenario-packet.md](starter-pack/project/.agents/templates/role-review-scenario-packet.md) |
| 安装、合同与 profile | [starter-pack/README.md](starter-pack/README.md) |
| 显式源仓自检 | [verify-workflow-self-check.sh](starter-pack/scripts/verify-workflow-self-check.sh) |

## 分层架构

### 1. 全局层

跨项目稳定原则见全局 AGENTS；项目知识和当前任务不放入全局模板。

### 2. 项目层

项目 AGENTS、references 和工具配置承载项目约定；安装与同步边界见 starter README。

### 3. 复杂任务层

创建或明确迁移才读取相关模板；日常维护和精简交接见 [routing-planning](starter-pack/project/.agents/references/workflow/routing-planning.md)。

### 4. 运行证据层

日志和 manifest 是证据产物，不是另一份任务账本；见 [verification-evidence](starter-pack/project/.agents/references/workflow/verification-evidence.md)。

## Task path

### Fast path

适用条件与必要验证由项目 AGENTS 判断；普通测试、review 或验收词本身不升级流程。

### Complex-task path

复杂任务的状态、执行切片与交接见 routing-planning；不在本索引重复操作顺序。

## Risk Tier 与验证

风险与范围判断见项目 AGENTS，实际检查入口见 validator-map；局部 PASS 不替代必要的最终候选验证。

## Behavior / Example Contract

适用行为契约见 [routing-planning](starter-pack/project/.agents/references/workflow/routing-planning.md)。

## Role Reviewer

角色挑战与机械委派是不同合同。触发、授权和主 Codex 裁决见 [reviewer-governance](starter-pack/project/.agents/references/workflow/reviewer-governance.md)。

## Release Artifact Source Gate

发布来源与充分证据见 [verification-evidence](starter-pack/project/.agents/references/workflow/verification-evidence.md)。

## Structural Index / Graphify / CodeGraph

索引是可选定位辅助；试点、只读查询与刷新边界见 [tooling-safety](starter-pack/project/.agents/references/workflow/tooling-safety.md)。

## Validators / Smoke / Evals

运行检查按实际安装合同和当前风险选择，见 validator-map 与 starter README。源仓保障资产保持可定向读取；检索/打包 ignore 只是默认发现范围，不是读取安全隔离。

## 接入流程

安装、同步、备份与回滚只引用 starter README 和 apply 脚本。源码中的四个兼容 Skill 保留迁移参考；新安装不分发，用户改过或来源不明的旧文件安全保留。

## Profiles

base 默认；full、assist preset 和业务 profile 显式选择。保护差异与 smoke 入口见 starter README 和各 profile README。

## 不采纳项

不增加默认 agent 团队、动态工作流引擎、向量记忆、自动索引刷新或第二套任务状态；不将 live 模型实验设为默认检查。

## 维护原则

规则只在 owner 维护。本索引不再内嵌整份模板，也不复制操作步骤或 Gate 条件；变更仍须完成受影响的适用验证，并保留失败、未验证范围和剩余条件。
