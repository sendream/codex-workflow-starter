# Task Plan

## Task
把 Tooling Integration Layer 落到 starter-pack：风险分级、工具登记表、验证矩阵、Stop hook 降噪和对应 smoke/eval。

## Current phase
- 阶段：收口中
- 最近计划同步时间：2026-04-25

## Goal
- [x] 新增 `tooling-map.md`，作为外部工具登记唯一入口
- [x] 在项目 `AGENTS.md` 固化 `Risk Tier` 和工具接入边界
- [x] 在 `task_plan.md` 模板加入 `Requirement Contract`、`Risk Tier`、`Verification Matrix`
- [x] 让 `ship-check`、`code_review.md`、`project-context` 引用 tooling map，而不是各自散列工具规则
- [x] 调整 full profile Stop hook：默认 warning，strict mode 才 block
- [x] 新增 smoke/eval 覆盖，防止后续退化
- [x] 同步方案总文档 `codex_multi_project_final_total_v5.md`

## Traceability
- Requirement ID：workflow-tooling-layer
- Feature ID：starter-pack-quality-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议：新增低流程税工具接入层和 Stop hook 降噪

## Risk Tier
- Tier：high
- 理由：starter-pack 流程规则和 hook 行为改造，会影响后续项目初始化与长期开发体验。
- 流程强度：full complex path

## Requirement Contract
- 需求来源：用户同意“tooling-map + Risk Tier + Verification Matrix + Stop hook 降噪 + smoke/eval”优化方案。
- 目标：长期项目保持低流程税，同时具备可验证的质量推进机制。
- 非目标：不默认安装或运行 ast-grep、Semgrep、Gitleaks、OpenRewrite、Repomix；不引入第二套 agent 主流程；不修改 Codex Home 或业务项目。
- 验收标准：base/full smoke、eval、负向 eval、starter contract、diff check 通过。
- 变更边界：base starter-pack + full profile + 方案总文档；global 不改。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 把所有工具直接写进 `AGENTS.md`：短期快，但主流程会膨胀
  2. 每个工具做独立 skill：扩展强，但会产生多权威和触发冲突
  3. 新增 `tooling-map.md` 中间层，主流程只按风险引用工具类别
- Decision：采用 `tooling-map.md + Risk Tier + Verification Matrix`
- Trade-offs：多一个登记表，但避免主流程和模板被工具细节污染
- User approval：explicit

## Scope
本次已改：
- `codex_multi_project_final_total_v5.md`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/references/project-conventions.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/templates/project-bootstrap-checklist.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/validate-bootstrap.sh`
- `starter-pack/project/.agents/evals/case-15-risk-tier-and-verification-matrix.md`
- `starter-pack/project/.agents/evals/case-16-tooling-map.md`
- `starter-pack/project/.agents/evals/case-17-stop-hook-soft-gate.md`
- `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/state/README.md`
- `starter-pack/profiles/full/README.md`
- `starter-pack/README.md`
- 根目录三文件

本次未改：
- 未修改全局 Codex Home
- 未修改业务项目
- 未默认安装或启用任何外部工具
- 未新增 Graphify 自动生成逻辑
- 未新增工具自动 hooks

## Minimal file set
当前阶段最小相关文件集合：
- starter-pack project 规则、skills、templates、smoke/eval
- full profile `planning-hook.py` 和 smoke
- README / bootstrap checklist / 方案总文档

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、test-driven-development、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：created

## Assumptions
- 外部工具应作为确定性辅助检查，不成为新的流程权威。
- 中大型项目需要风险分级决定流程强度，而不是所有任务一刀切。
- Stop hook 默认阻断会在长期开发中形成流程税，应改为 strict 才阻断。

## Constraints
- 未引入新依赖。
- 未破坏 `requirements-to-plan` 与 `ship-check` 的显式触发风格。
- 未把工具细节写进全局 `AGENTS.md`。
- 未改变 Graphify 显式刷新原则。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| starter-pack 规则/模板 | base smoke、eval | 无 | diff review | block |
| full profile hook | full 临时应用 smoke、strict/warning 行为验证 | 无 | diff review | block |
| eval case | 正向 eval、删除 case 的负向 eval | 无 | diff review | block |
| shell/python 脚本 | syntax / py_compile / smoke 覆盖 | 无 | diff review | block |
| 方案文档 | diff review、diff check | 无 | 内容一致性复核 | warn |

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| smoke/eval | 先增加新断言和 required cases | 红灯：base smoke 失败 27 项，eval 缺 3 个 case | done |
| templates/references/skills | 增加 tooling-map、Risk Tier、Verification Matrix | base smoke + eval 通过 | done |
| full profile hook | Stop 默认 warning，strict 才 block | full 临时 git 仓库应用后 smoke 通过 | done |
| docs | 更新 README、bootstrap checklist、方案总文档 | diff review + smoke 覆盖 | done |
| final verification | base/full/eval/负向验证/contract/diff check | 全部通过，未同步真实项目 | done |

## Acceptance criteria
- [x] base smoke 检查 `tooling-map.md`、Risk Tier、Verification Matrix
- [x] eval runner 强制要求新 case 存在
- [x] full smoke 检查 Stop hook strict/warning 语义
- [x] `ship-check` 能按 tooling map 判断需要的工具检查
- [x] `code_review.md` 能按风险推荐工具辅助 review
- [x] Stop hook 默认不因未完成 checklist 阻断普通结束

## Evidence required before done
- [x] 已记录红灯验证
- [x] 已记录 base smoke
- [x] 已记录 eval
- [x] 已记录 full profile smoke
- [x] 已记录 Stop hook warning/block 验证
- [x] 已记录负向 eval
- [x] 已记录 `git diff --check`

## Risks
- 风险 1：模板字段增加，真实项目使用时仍需坚持按 `Risk Tier` 最小填写，避免人为把流程变重。
- 风险 2：`tooling-map.md` 只是登记入口，真实项目需要 owner 补实际命令和阻断策略。
- 风险 3：本轮未同步 Codex Home 和业务项目，后续同步需要 dry-run / merge，避免覆盖项目事实。

## Open questions
- 是否需要提交并推送：待用户确认。
- 是否需要同步到 Codex Home 和业务项目：待用户确认。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-25 | 从 `starter-pack/project` 工作目录运行带 `starter-pack/project/...` 前缀的命令 | 路径错误，不作为红灯证据 | 从仓库根重新运行 smoke/eval |
| 2026-04-25 | 在非 git 临时目录验证 full profile 默认 `git-root` hooks | full smoke 失败 2 项：不是 git repo，hook 无法从子目录解析 git root | 临时目录先 `git init` 再应用 full profile |
