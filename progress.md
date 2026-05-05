# Progress

## Status
- 当前阶段：已完成
- 更新时间：2026-05-05
- 结论：已完成本轮最终优化。工作流新运行态统一写入 `.agent-state/`，旧 `.agents/state` / `.agents/runs` 仅兼容读取；新增 hooks runtime self-check、最小 workflow behavior eval、review severity、External Skill Intake trigger eval 和 Docs Freshness 条件触发规则。
- 追加修复：用户授权后确认两个业务项目已经 trusted，`degraded` 是 `verify-hooks-runtime.sh` 未解析 Codex project trust 配置导致；已修复 trust 识别并补回归。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | 读取了 executing-plans / TDD 精神；按项目规则未创建 worktree |
| brainstorming | light | 本轮为既定方案收口，不展开 full spec |
| risk_tier | standard | 修改 workflow starter 文件，不改业务项目 |
| impact_scope | file-linked | 影响 scripts / templates / docs / smoke / eval |
| read_before_decide | done | 已复核 starter 目录、full profile、document profile、README 和方案文档残留旧路径 |
| tooling-router | done | behavior eval 证明 run evidence 写入 `.agent-state/runs`，approval-required 不执行命令 |
| hooks runtime | done | 新增 `verify-hooks-runtime.sh`，诊断 feature flag、trust、hook root、state dir、strict flag、未知 hooks、并发风险 |
| hooks trust parsing | done | 解析 `config.toml` 的 `[projects] trust_level`，兼容 WSL / Windows 路径 |
| docs-freshness | done | 条件触发写入 workflow details / README / contract |
| external_skill_intake | done | 增加 positive/negative prompts、collision、permission、artifact、exit criteria |
| code_review | local-checklist | findings severity 已改为 `S0/S1/S2/S3` |
| push_gate | not-needed | 用户未要求提交/推送 |

## Changed Files Manifest
| repo | branch | base | path | type | notes |
|---|---|---|---|---|---|
| codex-workflow | main | working tree | `starter-pack/project/.agent-state/*` | runtime template | 新增运行态目录说明和 ignore |
| codex-workflow | main | working tree | `starter-pack/project/.agents/scripts/*` | scripts | 路径迁移、behavior eval、hooks runtime self-check |
| codex-workflow | main | working tree | `starter-pack/profiles/full/project/.agents/scripts/*` | scripts | full hooks 状态路径迁移和 smoke 同步 |
| codex-workflow | main | working tree | `starter-pack/profiles/document-ingestion/*` | profile | MarkItDown artifact 路径改为 `.agent-state/runs` |
| codex-workflow | main | working tree | `starter-pack/project/AGENTS.md` / `code_review.md` / refs / skills / templates / evals | workflow rules | 新增最终合同和轻量 gate |
| codex-workflow | main | working tree | `starter-pack/README.md` / `codex_multi_project_final_total_v5.md` / contract | docs + verification | 同步最终设计和验证合同 |
| codex-workflow | main | working tree | 根三文件 | workflow state | 切换到本轮最终优化状态 |
| codex-workflow | main | 487cf37 | `verify-hooks-runtime.sh` / base+full smoke | bugfix | 修复 trusted project 误报 degraded |

## Validation
| check | result | evidence |
|---|---|---|
| base smoke | pass | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` |
| workflow eval | pass | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` |
| hooks runtime self-check | pass | `starter-pack/project/.agents/scripts/verify-hooks-runtime.sh --format json` 输出合法 JSON，状态为 `degraded` 因 project trust 需人工确认 |
| full profile apply + smoke | pass | 临时 git 仓库执行 `apply-starter-pack.sh --profile full` 后运行 `.agents/scripts/verify-workflow-smoke.sh` |
| document ingestion apply + smoke | pass | 临时 git 仓库执行 `apply-starter-pack.sh --profile document-ingestion` 后运行 `.agents/scripts/verify-document-ingestion-smoke.sh` |
| starter contract | pass | `starter-pack/scripts/verify-starter-pack-contract.sh` |
| diff whitespace | pass | `git diff --check` |
| trust parsing regression | pass | base smoke / full profile smoke 新增 trusted config 回归 |

## Verification Waivers
- none。

## Browser / UI Evidence
- not-needed。

## Red-team Review
- 结论：未发现阻断项。
- 已检查：没有默认启用 Graphify；没有新增重型运行层；没有把外部 skill 批量安装；普通 workspace 编辑不要求确认；风险确认只在提交/推送/外部写/破坏性/生产或敏感操作前触发。

## Next Action
- 如用户要求，再执行提交/推送并同步 Codex Home / 业务项目。

## Handoff
- 当前阶段：已完成。
- 已完成：最终优化、文档同步、base/full/document/contract 验证。
- 正在做：none。
- 下一步：等待用户决定是否提交/推送/同步。
- 必须先读的文件：`task_plan.md`、`progress.md`、`starter-pack/README.md`。
- 归档建议：完成提交后可归档到 `.agents/tasks/20260505-final-workflow-hardening/`。
- 归档状态：not-archived。
- 当前最大风险：trust 识别修复尚未提交/推送并重新同步到业务项目。
