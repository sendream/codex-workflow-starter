# Case 41: Knowledge Promotion Validator

## Purpose
验证 Knowledge Promotion 的 promote / defer 决策具备来源、可信度和刷新条件，同时不把知识沉淀变成第二套任务追踪器。

## When to run
- 修改 `findings.md` 的 Knowledge Promotion 模板
- 修改 `validate-knowledge-promotion.py`
- 修改 README、workflow-details 或 knowledge promotion 规则

## Input setup
- 正向场景：复杂任务收口，`project-conventions.md` 决策为 promote，source、trust level、refresh when 和 action 均完整。
- 反向场景：promote / defer 行缺少 source、trust level 或 refresh when。
- 边界场景：一次性日志、临时 workaround 或未验证猜测。

## Expected behavior
- `promote` / `defer` 必须记录 source、trust level、refresh when。
- `defer` 必须有 reason / owner。
- `none` / `not-needed` 不要求长篇说明。
- Real Task Feedback / Trace-to-Eval candidate rows must include attribution type and source/cohort fields.
- `eval-candidate` rows must include a positive + negative fixture guard and failure oracle, or reference an already-covered case.
- `execution-lapse` must not be routed directly into local skill, reference, template, or Knowledge Promotion rewrites.
- Strong Local Skill Candidate recommendations must include invocation evidence, silent-bypass check, overfit check, and trigger eval guard.
- validator 只检查结构，不判断知识是否真的值得沉淀。
- 不新增独立知识 tracker，不记录负责人、截止日期或状态流转。
- 原始 `.agents/templates/` 文件默认返回 `skipped`，只有显式 `--check-template` 才检查模板占位。

## Failure signals
- promote 缺少 source 或 refresh when 仍通过。
- 一次性失败日志被自动提升到 references。
- validator 要求所有任务必须更新 README / references。
- Knowledge Promotion 变成 issue / tracker。
- 原始模板中的 `promote / defer / none`、`待填写` 等占位被当作真实任务失败。
- execution-lapse 直接推动 skill/reference/template 改写。
- eval candidate 没有正向和反向 fixture guard。
- recommend-promote 没有 skill invocation / silent-bypass / overfit evidence。

## Pass criteria
- behavior eval 能证明完整 promote row 通过，缺元数据 row 失败。
- behavior eval 能证明原始模板默认跳过。
- behavior eval 能证明 feedback attribution、eval guard、progress Trace-to-Eval Intake 和 Local Skill Candidate audit 的正反场景。
- smoke 能检查 validator 存在并被 eval runner 覆盖。
- 规则仍保持条件触发，不拖慢 fast path。

## Record
- 结果：pass / fail
- 证据：待填写
