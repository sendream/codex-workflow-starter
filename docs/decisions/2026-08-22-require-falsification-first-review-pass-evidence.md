# Require Falsification-First Review Pass Evidence

Status: accepted
Superseded by: none

## Problem

裁决性 reviewer 若只需输出 `pass`，确认性偏置几乎没有成本：空 findings 不能证明 reviewer 尝试过攻击送审声明。纯“更对抗”的语气又会鼓励 severity 通胀和虚假 finding，finding 数量也不能代表审查质量。

## Decision

裁决性 Role Reviewer 保持 evidence-neutral，但默认证伪优先。packet 路径的机器可读 `verdict=pass` 必须记录至少一项可复查的 `falsification_attempts`，说明 hypothesis、probe、evidence 和 outcome；全部 `not-applicable` 不能支持 pass。pass 只表示在声明范围和已执行探针内没有发现 material falsifier，不证明实现正确。

当前 schema、证据绑定和角色差异化探针由 [`reviewer-governance.md`](../../starter-pack/project/.agents/references/workflow/reviewer-governance.md) 及相应 validator 拥有；本记录不复制字段合同。

## Alternatives considered

- 维持不成文实践：优秀审查者可能主动做证伪，但机器可读 pass 仍存在零工作证明的通道。
- 只要求对抗性语气：无法证明执行过探针，且容易把尖锐措辞误当证据。
- 用 finding 数量、阻断率或双 reviewer 辩论衡量质量：会制造 KPI 激励、增加成本并稀释主 Codex 的最终裁决责任。

## Consequences

pass 获得最低限度的工作证明，未发现问题和证伪失败仍是有效结果。reviewer 无法形成可执行探针时必须返回 incomplete，而不能用 `not-applicable` 伪装通过。该义务只约束 packet 路径；用户独立组织的人肉外部审查不被强制填写新表，但 finding 回流仍受 Evidence Level 和 disposition 约束。
