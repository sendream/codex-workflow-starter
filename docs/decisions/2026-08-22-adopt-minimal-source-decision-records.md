# Adopt Minimal Source Decision Records

Status: accepted
Superseded by: none

## Problem

多轮 workflow 治理裁决只存在于对话转发中，后续讨论只能用“不要重开”口头维护，已放弃方案与取舍理由难以稳定检索。与此同时，既有 DeepSeek 评估明确拒绝把大型 Agent Note 治理体系装进 Minimal Harness 产品，因为 class、catalog、invariant、归档和机检会复制正在删除的治理递归；见 [`2026-08-15-deepseek-harness-integration-assessment.md`](../2026-08-15-deepseek-harness-integration-assessment.md)。缺少源仓 rationale 记录与拒绝产品级 Agent Note 治理不是同一个问题。

## Decision

在源仓 `docs/decisions/` 采用最小决策记录：稳定扁平路径、文件内状态、四节正文和显式替代方案。它只服务源仓 process，不进入 Starter Pack，不接管产品架构，也不建立 class、中央 index、格式 validator、archive 层或自动 lifecycle。

08-15 对完整 Agent Note 产品治理的拒绝继续有效。本决策只吸收“为长期取舍保留可引用 rationale”这一点，并以最小形态服从该拒绝所揭示的治理递归风险。

## Alternatives considered

- 继续只在聊天中保存终裁：成本最低，但 compaction、跨工具转发和新会话会反复丢失 alternatives，已经产生重复说明税。
- 复制 DeepSeek Harness 的双轴 Agent Notes、manifest 和 verify 门：检索与冻结更强，但规模和维护面远超当前源仓需求，并直接违反 08-15 的产品边界。
- 把决策模板分发给业务项目：会给所有项目增加固定流程税；业务任务已有三文件和项目自有文档，本仓没有证据要求统一 ADR 体系。

## Consequences

重大且易重开的 source-process 取舍获得稳定引用点，旧 architecture / assessment 仍保持各自 owner。记录质量先依赖人工审查；在出现实际格式漂移前不增加 validator。缺少 proposed 状态意味着讨论材料仍在会话或既有计划中，只有裁定后的结论进入本目录。
