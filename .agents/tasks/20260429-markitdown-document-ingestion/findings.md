# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：MarkItDown document ingestion profile
- 开始时间：2026-04-29
- 外部资料处理规则：MarkItDown 官方资料仅作为工具能力和安全边界依据；执行依据以用户要求、本仓库 `AGENTS.md` 和 starter-pack 现状为准。

## Key Findings

### Finding 1
- 时间：2026-04-29
- 来源：Microsoft MarkItDown README
- 结论：MarkItDown 适合把 PDF、Word、PowerPoint、Excel、HTML、CSV/JSON/XML、图片、音频、ZIP、YouTube、EPub 等资料转成 Markdown，面向 LLM/text analysis pipeline。
- 影响：适合作为需求文档/外部资料摄取工具，不适合作为高保真文档转换或默认代码工作流工具。
- 是否需要调整计划：是

### Finding 2
- 时间：2026-04-29
- 来源：MarkItDown README Security Considerations
- 结论：MarkItDown 以当前进程权限执行 I/O；`convert()` 可处理本地文件、远程 URI 和 byte stream，官方建议不可信输入要限制路径、URI scheme 和网络目标，并优先用更窄 API。
- 影响：starter 只能给显式 wrapper 和安全边界，不默认启用 URL/MCP。
- 是否需要调整计划：是

### Finding 3
- 时间：2026-04-29
- 来源：MarkItDown-MCP README
- 结论：MarkItDown-MCP 提供 `convert_to_markdown(uri)`，支持 `http/https/file/data` URI；服务无认证，按运行用户权限读本机和网络，官方建议只在本地可信 agent 使用，不要绑定非 localhost。
- 影响：MCP 不进入默认 profile；如未来接入，必须单独 profile + sandbox + approval。
- 是否需要调整计划：是

## External / Visual Findings
- 本轮无浏览器 UI / 图片分析。
- MarkItDown 来源：`https://github.com/microsoft/markitdown`

## Errors / Failed Attempts
- 第一次 wrapper 设计中，`--dry-run` 仍会创建输出目录；已修正为 dry-run 只打印计划，不创建 artifact 目录，避免“预演也改文件”的副作用。

## Decisions

### Decision 1
- 决策内容：新增 `document-ingestion` 可选 profile，而不是 base 默认能力。
- 原因：资料摄取不是每个项目都需要；MarkItDown 依赖和权限面不适合默认打开。
- 备选方案为什么不用：默认安装会增加依赖和安全风险。

### Decision 2
- 决策内容：默认只提供 CLI wrapper，不启用 MarkItDown MCP。
- 原因：MCP 支持 URI 且无认证，长期运行会扩大本机文件和网络访问面。
- 备选方案为什么不用：MCP 更方便但不符合当前“工具显式、权限最小”的工作流原则。

### Decision 3
- 决策内容：转换结果只作为外部资料 artifact，稳定事实再摘要进 `findings.md`。
- 原因：避免长文档污染三文件和上下文。
- 备选方案为什么不用：把转换全文直接写入 `findings.md` 会增加流程税和上下文膨胀。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `README.md` | yes | done | 说明 document-ingestion profile |
| `tooling-map.md` | yes | done | 登记 document-convert |
| `project-conventions.md` | no | not-needed | 不改变通用项目约定 |
| `common-pitfalls.md` | no | not-needed | 可选 profile 内单独记录安全边界 |

## Reboot facts
- 当前阶段：完成待用户确认
- 目标：把 MarkItDown 作为显式可选资料摄取工具融入 starter-pack。
- 已学到的关键事实：MarkItDown 有价值，但 MCP 和 URL 输入不适合默认启用。
- 已完成的事项：新增 `document-ingestion` profile、wrapper、reference、eval/smoke；更新 tooling-map、tooling-router、skills、README、方案文档、CI contract 和 starter-pack contract。
- 下一步：等用户确认是否提交、推送或同步到 Codex Home / 业务项目。
