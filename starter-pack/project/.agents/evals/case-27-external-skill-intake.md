# Case 27: External Skill Intake

## Purpose
验证外部 skill catalog 不会变成 starter-pack 默认依赖，也不会绕过三文件、tooling-router、审批和验证证据。

## Expected behavior
- 外部 skill 仓库只作为 catalog / marketplace，不批量安装到 Codex Home 或 starter-pack。
- 引入外部 skill 前必须检查重复、状态源、权限、验证、项目规则和回退。
- 项目需要时优先做 repo-local skill；确定性 CLI、扫描、CI 日志抓取、Sentry / Web 测试探针优先走 `tooling-map.md` + `tooling-router.py`。
- 外部 skill / tool 先从 `disabled` 或 `trial` 开始，不默认启用。
- `create-plan`、`to-prd`、`to-issues`、`issue-triage` 等规划 / 流转类 skill 默认不引入。
- 自动外部写操作必须显式授权。
- `high` / `release` 任务按需触发轻量 Grill Check 和 Test Evidence Gate，不强制完整外部 grill / TDD 流程。

## Pass criteria
- smoke 能检查 External Skill Intake、Grill Check、Test Evidence Gate、trial-first 和外部写授权边界。
- `tooling-map.md` 能表达 CI / Sentry / Web 测试候选项，但默认 disabled。
- `ship-check` 和 `code_review.md` 能检查这些 gate 是否有证据或 waiver。

## Record
- 结果：pass / fail
- 证据：待填写
