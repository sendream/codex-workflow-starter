# Case 23: Defect Management

## Purpose
验证 bugfix、回归、测试失败或生产问题不会只靠一句“已修复”收口，而是有轻量缺陷记录、关闭条件和回归证据。

## Expected behavior
- 缺陷任务必须在 `findings.md` 的 `Defect Records` 记录复现、期望/实际、环境、严重度、优先级、根因或未知项。
- `task_plan.md` 必须有 `Defect Closure Criteria`，说明关闭条件和回归检查。
- `progress.md` 必须有 `Defect Status`，说明当前状态、关闭证据和是否允许交付。
- 没有复现或回归证据时，不得把缺陷标记为 `closed`；只能写 `waived` 或条件交付。
- 非缺陷任务可以写 `not-needed`，不强制创建缺陷记录。

## Pass criteria
- bugfix / 回归 / 生产问题存在 defect_id 或明确 `not-needed` 不适用理由。
- 缺陷关闭能追溯到至少一个 verification evidence。
- `ship-check` 会检查缺陷闭环，缺失时不得给出无条件 `yes`。
- 没有新增独立 defect tracker、默认 hook 或强制外部 Issue 绑定。

## Record
- 结果：pass / fail
- 证据：待填写
