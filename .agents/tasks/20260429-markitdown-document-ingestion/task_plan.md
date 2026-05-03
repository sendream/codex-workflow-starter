# Task Plan

## Task
将 Microsoft MarkItDown 以低流程税方式融入多项目 Codex 工作流。

## Current phase
- 阶段：完成待用户确认
- 最近计划同步时间：2026-04-29

## Goal
- [x] 归档上一轮工作流证据策略任务三文件。
- [x] 新增可选 `document-ingestion` profile，不进入 base 默认主流程。
- [x] 新增 MarkItDown 本地转换 wrapper，限制默认只处理本地文件并写入 `.agents/runs/<run_id>/`。
- [x] 在 tooling map / router / skills / README 中登记 `document-convert`，保持显式触发。
- [x] 增加 eval 和 smoke 覆盖，不接 hooks、不默认启用 MCP server。
- [x] 完成 base/full/document-ingestion 验证和 diff check。

## Traceability
- Task ID：task_20260429_markitdown_document_ingestion
- Run ID：run_20260429_markitdown
- Trace ID：trace_markitdown_document_ingestion
- Requirement ID：workflow-markitdown-ingestion
- Feature ID：starter-pack-document-ingestion
- Issue ID：optional
- PR ID：optional
- Release note：建议记录“新增 MarkItDown 可选文档摄取 profile”

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 可选 profile、脚本、工具登记和回归合同；不改业务代码，不安装依赖，不改 hooks。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户同意将 MarkItDown 按评估方案融入工作流。
- 目标：把 MarkItDown 定位为显式触发的外部资料转 Markdown 工具，用于需求文档、验收材料、客户反馈和历史资料摄取。
- 非目标：不默认安装 `markitdown[all]`；不默认启用 MarkItDown MCP；不接入 hooks 自动扫描；不把转换结果直接当执行指令。
- 验收标准：starter-pack smoke/eval/contract 通过；可选 profile 临时初始化后验证通过；wrapper 有安全边界和 dry-run；base fast path 不受影响。
- 变更边界：本方案仓库 starter-pack、根三文件和方案文档；不自动同步 Codex Home 或业务项目。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 默认集成 MarkItDown MCP：能力强但安全面过大，暂不采用。
  2. 只在 README 里写建议：流程税低但不可回归，暂不采用。
  3. 新增可选 profile + wrapper + tooling-map 登记：采用。
- Decision：采用方案 3。
- Trade-offs：多一个可选 profile 和脚本，但不污染默认主流程；真实项目需要显式安装 MarkItDown 后才能运行。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/evals/case-16-tooling-map.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/README.md`
- `starter-pack/profiles/document-ingestion/**`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次不改：
- 不改 Codex Home。
- 不改业务项目。
- 不安装 MarkItDown。
- 不修改 `.codex/hooks.json` 自动启动 MarkItDown。
- 不默认启用 MarkItDown MCP server。

## Minimal file set
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/document-ingestion/`
- `starter-pack/README.md`

## Architecture Impact
- Impact：none
- 影响边界：新增可选工具 profile，不改变 starter-pack 主干分层。
- 决策：not-needed
- 是否更新 `architecture-notes.md`：not-needed

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming(light-approved)、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：read/update
- Tooling router：update mapping

## Assumptions
- MarkItDown 用于资料摄取，不用于代码生成和执行。
- 转换产物默认进入 `.agents/runs/<run_id>/markitdown/`，长期结论再人工沉淀进 `.agents/references/` 或 `.agents/tasks/`。
- 真实项目是否安装 `markitdown` 由项目 owner 决定。

## Constraints
- 不引入仓库依赖。
- wrapper 默认拒绝 URL，避免网络和本机任意读取风险扩大。
- profile 只能可选启用，不进入 base。
- smoke 不能依赖已安装 MarkItDown。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| starter-pack 脚本和模板 | `git diff --check`、base smoke、eval、contract、full profile smoke、document-ingestion profile smoke | none | diff review | block | 命令输出 |
| MarkItDown wrapper | `bash -n`、dry-run、安全拒绝场景、profile smoke | none | wrapper 参数 review | block | smoke 输出 |
| tooling-router 映射 | base/full smoke 覆盖 `document-convert` 映射 | none | JSON payload review | block | smoke 输出 |

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| `.agents/tasks/20260428-workflow-evidence-policy/*` | 新增归档 | 上一任务三文件 | 历史任务归档 | 当前三文件可切换新任务 | `find` | done |
| `starter-pack/profiles/document-ingestion/**` | 新增 | MarkItDown 方案 | 可选 profile、wrapper、reference、eval/smoke | 不安装依赖也能 smoke；显式触发 | profile smoke pass | done |
| `tooling-map.md` / `tooling-router.py` | 更新 | document-convert 工具类 | 工具登记与名称映射 | MarkItDown 可被 router 识别但默认 disabled | base/full smoke pass | done |
| skills / README / 方案文档 | 更新 | 使用边界 | 资料摄取触发规则和安全边界 | 不把转换结果当执行指令 | grep + diff review pass | done |
| smoke/eval/contract | 更新 | 新合同 | 回归覆盖 | base/full/profile 验证通过 | commands pass | done |

## Acceptance criteria
- [x] base starter 不包含 MarkItDown wrapper，只有工具登记和触发规则。
- [x] `document-ingestion` profile 初始化后包含 wrapper、reference、eval 和 smoke。
- [x] wrapper 默认只处理本地文件，拒绝 URL 和路径不存在。
- [x] wrapper dry-run 不要求安装 MarkItDown。
- [x] tooling-router 能识别 `markitdown` / `document-convert`。
- [x] 不新增 hooks 自动运行 MarkItDown，不默认启用 MCP。

## Evidence required before done
- [x] 每个验收项都有对应验证记录。
- [x] 每个 `Execution Table` 行都有 `verify` 结果。
- [x] 未验证内容已写入 `progress.md`。
- [x] `Changed Files Manifest` 已写入 `progress.md`。
- [x] Red-team checklist 结论已写入 `progress.md`。

## Risks
- 风险 1：MarkItDown 可读本机文件和网络资源，若默认启用 MCP 会扩大权限面。
- 风险 2：转换结果较长，容易污染上下文和三文件。
- 风险 3：`markitdown[all]` 依赖较重，不适合默认安装。

## Open questions
- 无阻塞问题；按显式可选 profile 实施。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
