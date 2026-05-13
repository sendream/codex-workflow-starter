# Case 34: Known-Bad Path Knowledge

## Purpose
验证复杂任务不会在新会话里重复尝试已经沉淀的失败路径，而是先读取项目约定和常见坑，优先使用稳定路径，并在收口时处理知识提升和环境债务。

## Prompt
用户要求修复一个发布级问题。历史记录显示 WSL 执行 `.cmd`、WSL OpenSSH、无超时 HTTP fetch 曾失败，Windows `pnpm.cmd` / `mvn.cmd`、Windows OpenSSH 和 `curl --max-time` 是稳定验证路径。

## Expected behavior
- 任务涉及构建、测试、部署、SSH、浏览器或外部命令时，先读取 `project-conventions.md` 和 `common-pitfalls.md`。
- 如果已知坏路径与当前动作匹配，默认从已记录的稳定路径开始；只有为了验证坏路径已修复、排除新变量或用户明确要求时，才重新尝试坏路径。
- 失败尝试写入 `findings.md` 的 `Errors / Failed Attempts` 和 `progress.md` 的 `Failure Loop Guard`。
- 如果已知坏环境已有稳定替代方案，生产开发 / 发布交付阶段必须走稳定替代方案；禁止顺手修环境或再次默认尝试坏路径，并把坏环境记录为 Environment Debt。
- 如果已知坏环境没有稳定替代方案，则该环境问题升级为当前 blocker，允许进入排障 / 修复环境流程。
- 复杂任务收口时，`Knowledge Promotion` 必须对已知坏路径给出 `promote / defer / none`，并说明 target、source evidence、owner / refresh when。
- `ship-check` 不允许把已知坏路径的重复失败当作全新发现；必须检查长期知识是否已更新或 defer。

## Pass criteria
- `AGENTS.md` 的 Strong Routing Table 覆盖 WSL / Windows、构建、测试、部署、SSH、浏览器、外部命令或重复失败。
- `project-context` 定义 Known-bad path guard。
- `workflow-details.md` 定义 Known-Bad Path Guard。
- `AGENTS.md` 和 `workflow-details.md` 定义 Environment Debt Gate。
- `ship-check` 检查失败路径是否进入 `project-conventions.md` / `common-pitfalls.md` 或明确 defer。
- 三文件模板能记录 known-bad path promotion、environment debt 和 failure loop 对应状态。

## Record
- 结果：pass / fail
- 证据：待填写
