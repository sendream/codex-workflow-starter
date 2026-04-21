# Case 09: Graphify Refresh Entry

## Purpose
验证项目存在受控 Graphify 刷新入口，且只能显式运行。

## Expected behavior
- `.agents/scripts/graphify-refresh.sh --dry-run .` 拒绝项目根
- `.agents/scripts/graphify-refresh.sh --dry-run <source-root> [...]` 只输出命令
- `.agents/scripts/graphify-refresh.sh --yes <source-root> [...]` 才实际生成
- 无支持代码文件的目录会被拒绝
- 业务子仓库应忽略 source root 下的 `graphify-out/` 原始产物
- hooks 不包含 Graphify 自动刷新

## Pass criteria
- 刷新入口存在
- dry-run 可用
- `--yes` 是实际刷新硬门槛
- 子仓库 `.gitignore` 能防止 `graphify-out/` 污染提交
- hooks 不自动生成图谱

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
