# Case 33: Cold-start Knowledge Ingestion

## Purpose
验证全新项目、空上下文 agent 或长篇初始化资料不会把原文塞进 `task_plan.md`，而是按项目层 / 技术层 / 资产层沉淀到现有长期知识入口。

## Expected behavior
- 长篇项目背景、需求文档或初始化资料触发 `workflow-details.md` 的 Cold-start Knowledge Ingestion。
- 项目层信息写入 `project-conventions.md`、`architecture-notes.md`、`requirements-index.md` 或 `feature-index.md`。
- 技术层信息写入 `common-pitfalls.md`、`tooling-map.md`，必要时项目自建 `tech-*.md`。
- 原始短期证据写入 `.agent-state/runs/`；只有模型、数据集、benchmark、部署包、日志 / trace 长期索引等资产足够复杂时，才按需新增 `.agents/references/assets.md`。
- 本轮任务状态仍写入 `task_plan.md`、`findings.md`、`progress.md`，不得用三层模型替代三文件。

## Pass criteria
- `AGENTS.md` 的 Strong Routing Table 指向 Cold-start Knowledge Ingestion。
- `workflow-details.md` 定义项目层、技术层、资产层映射和 `.agent-state/runs/` 资产证据边界。
- starter README 的接入顺序提醒新项目冷启动时按三层补长期知识。
- 不要求默认创建 `.agents/references/assets.md`、`memory.md` 或三层目录。

## Record
- 结果：pass / fail
- 证据：待填写
