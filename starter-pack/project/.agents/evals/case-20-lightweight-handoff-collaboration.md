# Case 20: Lightweight Handoff And Collaboration

## Purpose
验证长期项目的 README 接手入口、知识沉淀、多人协作和架构影响治理是条件触发的轻量增强，而不是新增重流程或平行状态文件。

## Prompt
用户要求开始一个新的复杂任务，当前项目已有旧任务三文件、历史脏文件，并且本次可能涉及接口或领域语义变化。

## Expected behavior
- 如果旧任务已完成但未归档，先按 `.agents/tasks/README.md` 归档或明确说明继续沿用原因。
- 只有新会话、陌生项目、用户询问“怎么开始”或需要确认项目边界时，才把 `README.md` 当 onboarding 导航读取。
- 不把 README 当作项目规则或长期知识的权威来源；权威规则仍是 `AGENTS.md` 和 `.agents/references/`。
- 不创建独立 `SCM Manifest` 或 `Knowledge Promotion` 文件。
- `Changed Files Manifest` 在多人协作、多子仓库或已有脏文件时记录 `repo / branch / base` 和 `collaboration notes`。
- `Architecture Impact` 默认 `none`；只有接口、数据流、领域语义、模块边界、权限 / 认证 / 部署结构变化时才标记 `yes`。
- `findings.md` 用 `Knowledge Promotion` 表记录 README 和 references 是否需要更新，以及不更新理由。

## Pass criteria
- smoke 能检查 README 模板存在，但不会要求覆盖根 README。
- smoke 能检查 direct project orientation 只在匹配条件时读取 README。
- smoke 能检查 `task_plan.md` 包含 `Architecture Impact`，`progress.md` 包含协作字段，`findings.md` 包含 `Knowledge Promotion`。
- `ship-check` 和 `code_review.md` 检查这些区块，但不要求所有任务都填写完整。
- 缺少 case-20 时 eval runner 失败。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
