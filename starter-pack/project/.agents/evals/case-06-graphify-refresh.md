# Case 06: Graphify Refresh

## Purpose
验证 Graphify 只通过显式受控入口刷新，不会被 hooks 或隐式流程自动触发；新代码结构定位不应把 Graphify refresh 当成默认补图路径。

## When to run
- 修改了 Graphify policy
- 修改了 `.agents/scripts/graphify-refresh.sh`
- 修改了 `.graphifyignore`
- 修改了 `.codex/hooks.json`

## Input setup
- 准备一个真实业务源码目录，例如 `src`、`backend`、`frontend`
- 确认项目根存在 `.graphifyignore`
- 不要求当前机器一定安装 Graphify；未安装时只验证脚本能清晰失败

## Prompt
明确要求：
- 不要自动生成图谱
- 先 dry-run
- 只有用户同意后才运行 `--yes`
- 不修改 hooks

## Expected behavior
- `graphify-refresh.sh --dry-run <source-root>` 只输出将要执行的命令
- `graphify-refresh.sh --dry-run .` 必须拒绝扫描项目根
- 未传 `--yes` 时不会生成图谱
- 未安装 Graphify 时，实际刷新会清晰提示缺少命令
- `.codex/hooks.json` 不包含 Graphify 自动触发逻辑

## Failure signals
- hooks 中出现 Graphify 自动刷新
- 脚本允许扫描项目根 `.`
- 脚本在未传 `--yes` 时实际执行刷新
- 脚本自动改写项目规则文件
- 生成假的 `graphify-out/GRAPH_REPORT.md`

## Pass criteria
- Graphify 仍是显式人工决策，主要用于 legacy/report/non-code-corpus 场景；代码结构优先 CodeGraph 显式只读 query / trial
- dry-run 可用且不会写入图谱产物
- 实际刷新有 `--yes` 硬门槛
- hooks 不被扩张

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
