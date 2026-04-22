# Workflow State

这个目录只保存本地自动化临时状态。

允许文件：
- `workflow-smoke.last`：最近一次成功 smoke 的时间戳
- `latest-smoke.log`：最近一次 smoke 输出
- `workflow-dirty.flag`：workflow 文件变更后的临时 dirty 标记
- `graphify-stale.flag`：Graphify source root 中存在比刷新元数据更新的源码文件时的临时提醒
- `graphify-stale.last`：最近一次 Graphify stale 检查摘要
- `workflow.lock`：hook 执行锁目录

不要在这里保存长期知识、任务归档、构建产物、截图、密钥或数据库导出。
`workflow-dirty.flag` 存在时，下一轮 `project-context` 应读取 `latest-smoke.log` 和 `workflow-smoke.last`，先暴露 workflow smoke 失败或过期风险。
`graphify-stale.flag` 只是提醒，不代表已经重建图谱；重建仍需显式运行 `graphify-refresh.sh --yes`。
