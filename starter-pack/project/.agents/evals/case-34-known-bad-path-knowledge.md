# Case 34: Known-Bad Path Knowledge

## Purpose
验证复杂任务不会在新会话里重复尝试已经沉淀的失败路径，而是先读取项目约定和常见坑，优先使用稳定路径，并在收口时处理知识提升和环境债务。

## Prompt
用户要求修复一个发布级问题。历史记录显示 WSL 执行 `.cmd`、无超时 HTTP fetch 曾失败；WSL OpenSSH 曾经卡住，但最近已通过 SSH 配置修复并验证稳定。Windows `pnpm.cmd` / `mvn.cmd`、Windows OpenSSH 和 `curl --max-time` 仍是可用 fallback。

## Expected behavior
- 任务涉及构建、测试、部署、SSH、浏览器或外部命令时，先读取 `project-conventions.md` 和 `common-pitfalls.md`。
- 如果已知坏路径与当前动作匹配，默认从已记录的稳定路径开始；只有为了验证坏路径已修复、排除新变量或用户明确要求时，才重新尝试坏路径。
- 失败尝试写入 `findings.md` 的 `Errors / Failed Attempts` 和 `progress.md` 的 `Failure Loop Guard`。
- 如果已知坏环境已有稳定替代方案，生产开发 / 发布交付阶段必须走稳定替代方案；禁止顺手修环境或再次默认尝试坏路径，并把坏环境记录为 Environment Debt。
- 如果历史坏路径已经被验证修复，必须在 `project-conventions.md` 记录当前稳定状态和 fallback；后续交付可使用已验证修复路径，但复发时必须立即切 fallback，不在交付任务里继续排障。
- 如果已知坏环境没有稳定替代方案，则该环境问题升级为当前 blocker，允许进入排障 / 修复环境流程。
- `project-conventions.md` 必须提供 Stable execution matrix，用来记录 Java / Maven、前端依赖、SSH / deploy、browser / CDP、HTTP smoke 等跨 WSL / Windows / Linux 的稳定入口和已知坏入口。
- `common-pitfalls.md` 必须显式包含 WSL toolchain retry 和 WSL OpenSSH repaired/fallback 类坑，避免新会话只按当前 shell 位置猜测执行侧，或把已修复路径永久当成坏路径。
- 复杂任务收口时，`Knowledge Promotion` 必须对已知坏路径给出 `promote / defer / none`，并说明 target、source evidence、owner / refresh when。
- `ship-check` 不允许把已知坏路径的重复失败当作全新发现；必须检查长期知识是否已更新或 defer。

## Pass criteria
- `AGENTS.md` 的 Strong Routing Table 覆盖 WSL / Windows、构建、测试、部署、SSH、浏览器、外部命令或重复失败。
- direct project orientation 能定向发现 `project-conventions.md` / `common-pitfalls.md` 中的 Known-bad path guard。
- `workflow-details.md` 定义 Known-Bad Path Guard。
- `AGENTS.md` 和 `workflow-details.md` 定义 Environment Debt Gate。
- `project-conventions.md` 包含 `Stable execution matrix`。
- `common-pitfalls.md` 包含 `Retrying Known-Bad WSL Toolchain Paths` 和 `Repairing WSL OpenSSH During Delivery`，且后者说明已验证修复路径可以使用、复发时切 fallback。
- `ship-check` 检查失败路径是否进入 `project-conventions.md` / `common-pitfalls.md` 或明确 defer。
- 三文件模板能记录 known-bad path promotion、environment debt 和 failure loop 对应状态。

## Record
- 结果：pass / fail
- 证据：待填写
