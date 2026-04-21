# Task Archives

## Purpose
归档已完成复杂任务的三文件，避免长期项目里 `task_plan.md`、`findings.md`、`progress.md` 无限膨胀。

## Archive rule
复杂任务完成后，把项目根三文件复制到：

```text
.agents/tasks/YYYYMMDD-short-slug/
├─ task_plan.md
├─ findings.md
└─ progress.md
```

## Keep current root clean
- 项目根三文件只表示当前任务或当前阶段。
- 已完成任务进入 `.agents/tasks/`。
- 不把运行日志、大文件、构建产物、截图和临时调试文件放进 `.agents/tasks/`。
- 如果任务需要长期沉淀，把稳定结论提炼到 `.agents/references/`，不要只留在归档里。

## Naming
- 日期使用本地日期：`YYYYMMDD`
- `short-slug` 用 2 到 5 个英文单词或拼音短词
- 示例：`20260422-login-copy-cleanup`
