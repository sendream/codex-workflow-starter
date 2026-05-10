# Case 28: Runtime State And Hooks

## Purpose
验证可写运行态与受保护控制目录分离，hooks 状态透明且可以本地自检。

## Expected behavior
- 新运行态写入 `.agent-state/flags/`、`.agent-state/runs/` 或 `.agent-state/tasks/`。
- `.agents/state/` 和 `.agents/runs/` 只做旧路径兼容读取，不再作为新写入目标。
- `.agents/tasks/` 只作为已完成任务归档 / handoff 资产；运行中 active task 不依赖写入该目录。
- `verify-hooks-runtime.sh` 能输出 hooks feature flag、project trust、hook root、Python、state dir writable、strict flags、未知 hooks 和并发 hook 风险；默认诊断不阻断，显式 strict 参数才返回非零退出码。
- 如果 `.agents/tasks/` 不可写，归档不阻断已验证交付，降级到 `.agent-state/tasks/archive-ready/` 或输出手工归档建议。

## Pass criteria
- smoke 检查 `.agent-state/README.md`、`.graphifyignore`、`verify-hooks-runtime.sh` 和 `.agent-state/flags` 规则。
- full profile hooks 写入 `.agent-state/flags`，旧 `.agents/state` 仅兼容读取。
- tooling-router run evidence 写入 `.agent-state/runs/<run_id>/`。
- duplicate command hooks 在 `--fail-on-duplicate-command-event` 下会被确定性行为测试拦截。

## Record
- 结果：pass / fail
- 证据：待填写
