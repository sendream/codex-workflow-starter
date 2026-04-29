# Workflow Runs

这个目录保存本地运行证据，例如 `tooling-router.py --mode run` 生成的日志和 JSON 摘要。

除 `README.md` 和 `.gitignore` 外，本目录内容默认不提交。

允许内容：
- `<run_id>/tooling-router-result.json`
- `<run_id>/*.stdout.log`
- `<run_id>/*.stderr.log`

规则：
- `progress.md` 只引用关键 artifact 路径和结论，不粘贴整段日志。
- 不在这里保存密钥、cookie、token、HAR、数据库导出或生产数据。
- 需要长期归档的交接内容应进入 `.agents/tasks/`，不是本目录。
