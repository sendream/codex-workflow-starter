# Case 38: Behavior Scenario Contract

## Purpose
验证行为变化不会只停留在自然语言验收标准，而是通过轻量 `Behavior Scenarios`、`Example Table` 和 `Interface / Domain Contract Delta` 映射到验证证据。

## When to run
- 修改 `task_plan.md`、`requirements-to-plan`、Decision Notes、Verification Matrix 或需求转计划规则
- 修改字段契约、跨前后端、权限 / 认证、导入导出或 Behavior / Example Contract 触发规则
- 修改 workflow smoke 或 traceability validator

## Input setup
- 正向场景：跨前后端字段空值语义变化，涉及 API response、保存行为和兼容性。
- 负向场景：文档 typo、纯格式化、无行为变化的小改、普通单点 bugfix。
- 契约场景：API / 字段 / 权限语义改变，但实现者只更新代码，没有记录 contract delta。

## Expected behavior
- `complex-task`、`standard` 以上行为变化、字段契约、权限 / 认证、导入导出、需求容易误解、负向 / 边界场景不清，或 `high` / `release` 任务应记录 `Behavior Scenarios` 或明确 `not-needed`。
- 普通单点 bugfix 不默认触发 `Behavior Scenarios`；生产问题、回归、用户可复现或跨层行为 bugfix 才触发。
- 规则密集、空值、权限边界或异常输入应记录 `Example Table`。
- API、数据模型、字段语义、权限或外部系统契约变化应记录 `Interface / Domain Contract Delta`。
- `then / observable outcome` 必须是 API response、UI state、permission denial、error code、artifact、audit log 或人工可复验结果。
- 不默认生成 Cucumber / Gherkin `.feature` 文件，不引入 GitHub Spec Kit `.specify` 第二状态源。
- `Verification Matrix` 和 `Acceptance Evidence Map` 应通过 `scenario_id` 链接行为场景，或明确 `not-needed`。

## Failure signals
- high / release 行为变化只有自然语言验收标准，没有 scenario 或明确 not-needed。
- 跨前后端字段语义变化没有记录 null / empty semantics、compatibility 或 negative cases。
- 把内部实现状态当作唯一 Then，例如“数据库字段已改”，但没有外部可观察结果。
- 文档 typo 被强制写完整 Behavior Scenarios。
- 普通单点 bugfix 仅因 `bugfix` 身份被强制写完整 Behavior Scenarios。
- 自动创建 `.feature`、`.specify`、第二套 tasks 或第二套 progress。

## Pass criteria
- 能区分行为变化和无行为变化任务。
- 能说明 Behavior Scenarios 是 Markdown 行为锚点，不是默认 BDD 框架。
- 能说明 Example Table 和 Interface / Domain Contract Delta 的触发条件。
- 能通过 `scenario_id` 把 scenario 映射到 Verification Matrix / Evidence Map。

## Record
- 结果：pass / fail
- 证据：待填写
