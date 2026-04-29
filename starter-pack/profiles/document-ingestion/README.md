# document-ingestion profile

可选资料摄取 profile，用于把需求文档、验收材料、客户反馈或历史资料显式转换为 Markdown artifact。

默认行为：
- 不安装 MarkItDown。
- 不启用 MarkItDown MCP。
- 不修改 `.codex/hooks.json`。
- 只提供本地 CLI wrapper 和参考说明。

启用方式：

```bash
bash starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/project \
  --profile document-ingestion
```

验证：

```bash
bash .agents/scripts/verify-document-ingestion-smoke.sh
```
