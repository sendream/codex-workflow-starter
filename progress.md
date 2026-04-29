# Progress

## Status
- 当前阶段：完成待用户确认
- 更新时间：2026-04-29
- 结论：已实现 MarkItDown 可选 `document-ingestion` profile；默认不安装、不启用 MCP、不接 hooks，base 主流程只保留显式工具登记。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | `using-superpowers` 已读取 |
| brainstorming | light-approved | 上轮已给出方案，用户明确同意实施 |
| risk_tier | standard | starter-pack 可选 profile 和脚本增强 |
| impact_scope | file-linked | profile、tooling-map、router、skills、smoke 联动 |
| read_before_decide | done | 已读取三文件、tooling-map、router、smoke/eval |
| project-context | used | 按本仓库 AGENTS 约束执行 |
| requirements-to-plan | not-needed | 非业务需求转换 |
| planning-with-files | manual | 根三文件已切换到本任务 |
| tooling-map | done | 已新增 document-convert，默认 disabled |
| tooling-router | done | 已新增 markitdown/document-convert 映射 |
| verification_matrix | done | 已写入并完成验证 |
| Graphify | disabled | 不涉及刷新 |
| ship-check | done | 已完成本地收口验证 |
| code_review | done | 已完成 diff 和合同自检 |
| red_team | done | 已检查 MCP/hooks/URL 权限边界 |
| sensitive_guard | not-needed | 本轮不执行敏感操作 |
| push_gate | done | 用户已要求提交并推送；提交前执行本地交付自检 |

## Completed
- [x] 归档上一任务三文件到 `.agents/tasks/20260428-workflow-evidence-policy/`。
- [x] 初始化本次任务三文件。
- [x] 确认 MarkItDown 不进入 base 默认主流程。
- [x] 新增 `starter-pack/profiles/document-ingestion/`，包含 README、reference、wrapper、profile smoke 和 eval。
- [x] 在 tooling-map、tooling-router、skills、README、方案文档中登记 `document-convert`。
- [x] 更新 base/full smoke、workflow eval case 和 starter-pack contract。
- [x] 完成 base/full/document-ingestion/windows 组合回归和 diff check。

## In Progress
- none。

## Blocked By
- none。

## Changed Files Manifest
| repo | branch | base | path | type | notes |
|---|---|---|---|---|---|
| codex-workflow | main | 42a4047 | `task_plan.md` / `findings.md` / `progress.md` | workflow state | 切换到 MarkItDown 融入任务 |
| codex-workflow | main | 42a4047 | `.agents/tasks/20260428-workflow-evidence-policy/*` | archive | 归档上一任务三文件 |
| codex-workflow | main | 42a4047 | `starter-pack/profiles/document-ingestion/**` | profile | 新增 MarkItDown 可选 profile |
| codex-workflow | main | 42a4047 | `starter-pack/project/.agents/references/tooling-map.md` / `tooling-router.py` | tooling | 新增 document-convert |
| codex-workflow | main | 42a4047 | skills / README / smoke / eval / contract / CI | docs/tests | 更新触发规则和回归合同 |

## Validation
| check | result | evidence |
|---|---|---|
| initial audit | pass | 已读取三文件、tooling-map、tooling-router、smoke/eval |
| shell syntax | pass | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/profiles/document-ingestion/project/.agents/scripts/markitdown-convert.sh starter-pack/profiles/document-ingestion/project/.agents/scripts/verify-document-ingestion-smoke.sh starter-pack/scripts/verify-starter-pack-contract.sh starter-pack/scripts/apply-starter-pack.sh` |
| python syntax | pass | `python3 -m py_compile starter-pack/project/.agents/scripts/tooling-router.py starter-pack/project/.agents/scripts/validate-local-skills.py starter-pack/project/.agents/scripts/sensitive-command-guard.py` |
| base smoke | pass | `(cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh)` |
| base eval | pass | `(cd starter-pack/project && bash .agents/scripts/run-workflow-evals.sh)`，17 个 base case 通过 |
| document-ingestion profile | pass | 临时 git repo 应用 `--profile document-ingestion` 后，`verify-document-ingestion-smoke.sh` 和 `run-workflow-evals.sh` 通过，18 个 case 通过 |
| full + document + windows profile | pass | 临时 git repo 应用 `--profile full --profile document-ingestion --profile windows-browser-regression --merge-hooks --hook-root-strategy workspace-absolute` 后，full smoke、document smoke、windows smoke 通过 |
| starter-pack contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` |
| diff whitespace | pass | `git diff --check` |

## Run Evidence
| run_id | trace_id | tool / command | status | artifact | notes |
|---|---|---|---|---|---|
| run_20260429_markitdown | trace_markitdown_document_ingestion | base smoke/eval | passed | terminal output | base 不包含 wrapper，只登记显式工具 |
| run_20260429_markitdown | trace_markitdown_document_ingestion | document-ingestion profile smoke/eval | passed | temporary repo | dry-run 不依赖 MarkItDown 安装，拒绝 URI 和越界路径 |
| run_20260429_markitdown | trace_markitdown_document_ingestion | full+document+windows combined smoke | passed | temporary repo | profile 组合不破坏 full/windows 流程 |
| run_20260429_markitdown | trace_markitdown_document_ingestion | starter-pack contract + diff check | passed | terminal output | CI/contract 覆盖 profile |

## Verification Waivers
- 未安装并运行真实 `markitdown` 转换；原因是 starter-pack 不能引入默认依赖。本轮已验证 wrapper dry-run、安全拒绝、profile 初始化和工作流合同。真实项目启用该 profile 后，应由项目 owner 显式安装 `markitdown` 并用样本文档做一次实转验证。

## Browser / UI Evidence
- not-needed。

## Delivery Metadata
- Task ID：task_20260429_markitdown_document_ingestion
- Run ID：run_20260429_markitdown
- Trace ID：trace_markitdown_document_ingestion
- Release note：建议记录“新增 MarkItDown 可选文档摄取 profile”。
- Rollback：如验证失败，回退 `document-ingestion` profile、tooling-map/router/skills/smoke/eval/README 改动。

## Next Action
- 提交并推送当前方案仓库改动。

## Handoff
- 当前阶段：完成待用户确认。
- 已完成：评估、归档、profile/wrapper/tooling/skills/docs/smoke/eval/contract/CI 更新和本地验证。
- 正在做：提交并推送。
- 下一步：推送完成后，如需要落地到 Codex Home 或业务项目，再显式同步 starter-pack。
- 必须先读的文件：`task_plan.md`、`starter-pack/project/.agents/references/tooling-map.md`、`starter-pack/project/.agents/scripts/tooling-router.py`。
- 归档建议：完成后复制三文件到 `.agents/tasks/20260429-markitdown-document-ingestion/`。
- 归档状态：not-archived
- 当前最大风险：不要把 MarkItDown MCP 或 URL 输入默认打开；真实项目启用前需要显式安装和实转验证。
