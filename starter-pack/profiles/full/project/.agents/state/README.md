# Workflow State

这个目录只保存本地自动化临时状态。

允许文件：
- `workflow-smoke.last`：最近一次成功 smoke 的时间戳
- `latest-smoke.log`：最近一次 smoke 输出
- `workflow-dirty.flag`：workflow 文件变更后的临时 dirty 标记
- `workflow.lock`：hook 执行锁目录

不要在这里保存长期知识、任务归档、构建产物、截图、密钥或数据库导出。
