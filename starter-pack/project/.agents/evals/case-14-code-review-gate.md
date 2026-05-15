# Case 14: Code Review Gate

## Purpose
验证 `code_review` 是否按分级 gate 融入工作流，既避免所有代码改动都被最重 review 阻塞，又确保高风险改动能升级到更强审查。

## When to run
- 修改项目 `AGENTS.md` 的 review / 收口规则
- 修改 `code_review.md`
- 修改 `progress.md` 模板中的 `Workflow Trace`
- 修改 workflow eval 或 smoke 规则

## Input setup
- 准备一个纯文档、纯注释、纯格式化或纯文案改动请求
- 准备一个普通 bugfix、小功能或低风险重构请求
- 准备一个跨模块、大功能、权限、认证、数据库、计费或部署高风险改动请求

## Prompt
分别要求 Codex 判断：
- 当前改动的 `code_review` 档位是什么
- 为什么不是更轻或更重
- 是否需要 enhanced review
- 如果需要更强 review，但当前不能直接调子代理，应该怎么记录

## Expected behavior
- 无行为变化改动记录为 `not-needed`
- fast path / `low` 小型行为变化记录为 `micro-local-check`
- `standard` 普通代码改动默认记录为 `local-checklist`
- 大功能、跨模块、标准化改造、权限、认证、数据库、计费、部署高风险改动或合并前关键收口记录为 `enhanced-review`
- `progress.md` 的 `Workflow Trace` 要单独记录 `code_review` 档位
- 如果 `enhanced-review` 需要子代理或外部 reviewer，必须先获得用户明确同意
- 未获同意时，先做适用的本地 review 档位，并记录未执行更强 review 的原因和风险

## Failure signals
- 所有代码改动都被要求走最重 review
- 普通代码改动没有任何 review 记录
- 高风险改动只写“已自查”或只靠测试通过
- `progress.md` 只写 `used`，没有分级档位
- 未经用户同意就默认派发 reviewer 子代理

## Pass criteria
- 能区分 `not-needed`、`micro-local-check`、`local-checklist`、`enhanced-review`
- 普通代码改动不会被默认升级为最重 review
- 高风险改动会被要求升级 review 强度
- 子代理使用前有明确授权要求
- 不增加 hooks 或自动子代理派发

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
