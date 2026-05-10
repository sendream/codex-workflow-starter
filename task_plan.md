# Task Plan

## Task
按照用户确认的最终评审结论，做 workflow 的确定性回归硬化：补 hooks strict 门禁、Graphify no-auto-refresh、staged sensitive/runtime blocker 的低成本行为回归，并接入现有 CI 合同。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-10

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 核心脚本、eval、smoke、README、总方案文档和现有 CI workflow；不改业务项目、不改 Codex Home、不新增依赖。
- 流程强度：complex-task path + TDD red/green + focused verification + local checklist

## Requirement Contract
- 需求来源：用户要求“按照你的建议开始优化”。
- 目标：只采纳第三方报告中的“负向回归硬化”部分，把关键边界从文档规则固化为 deterministic behavior eval。
- 非目标：不引入 YAML/CSV runner；不新增第二套状态源；不默认启用 Graphify；不做 external skill no-bypass 的伪自动化测试；不默认改业务项目。
- 验收标准：
  - `verify-hooks-runtime.sh` 支持 strict 退出码。
  - `tooling-router.py --mode run` 不自动运行 Graphify。
  - `run-workflow-evals.sh` 覆盖 Graphify no-auto-refresh、staged sensitive/runtime blocker、hooks duplicate strict mode。
  - 现有 CI workflow 纳入 hooks strict regression。
  - README、workflow-details、总方案文档和相关 eval case 同步说明。
- 变更边界：只改 workflow 仓库文件。

## Design Checkpoint
- Brainstorming：light，用户已确认最终优化方向。
- Decision：采用最小 deterministic fixtures，不引入外置 runner 或新流程概念。
- Trade-offs：增加少量 shell/python 逻辑，换取关键边界可回归；避免 YAML/CSV runner 和外部 skill 伪测试造成维护负担。
- User approval：explicit

## Scope
本次会改：
- `.github/workflows/workflow-contract.yml`
- `starter-pack/project/.agents/scripts/verify-hooks-runtime.sh`
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/evals/case-28-runtime-state-and-hooks.md`
- `starter-pack/project/.agents/evals/case-29-workflow-behavior-evals.md`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次同步到：
- `/home/lsy/fish_asr`
- `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`

本次不改：
- Codex Home / trust config
- `.agents/references/` 目录结构
- 默认 Graphify 启用策略
- 外部 skill 执行路径

## Negative Constraints
- 不新增 YAML/CSV behavior runner。
- 不把 Graphify 接入 hooks 或 router 自动 refresh。
- 不把 external skill 边界伪装成 tooling-router 测试。
- 不新增依赖或 CI 外部服务。
- 不提交生成物、`__pycache__` 或临时运行产物。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `run-workflow-evals.sh` | 先写 failing fixtures | 最终优化方案 | 新增 3 个 behavior eval | Graphify / staged risk / hooks strict 可回归 | red run | 2 个预期失败，1 个既有通过 | yes |
| `tooling-router.py` | 禁止 run-only 工具类 | Graphify no-auto-refresh | `graphify` 在 run 模式 action=skip | 不执行自动 refresh 命令 | workflow eval | pass | yes |
| `verify-hooks-runtime.sh` | 增加 strict 参数 | hooks duplicate 风险 | `--fail-on-broken` / `--fail-on-degraded` / `--fail-on-duplicate-command-event` | strict 下返回非零 | workflow eval + direct regression | pass | yes |
| smoke / full smoke | 增加合同断言 | 新行为 | base/full smoke 覆盖新增边界 | overlay 不回退 | smoke | pass | yes |
| CI workflow | 扩展现有合同 | hooks strict | 新增 Hooks runtime strict regression step | duplicate hooks 在 CI 里失败 | direct snippet + contract | pass | yes |
| README / workflow-details / eval docs / 总方案 | 同步说明 | 行为硬化 | 记录 strict 参数和 behavior eval 覆盖面 | 文档与脚本一致 | smoke/diff | pass | yes |
| 提交推送 | commit + push | 用户要求 | `71fb8b4 test: harden workflow behavior regressions` | 远端 main 已更新 | git push | pass | yes |
| 业务项目同步 | apply starter-pack full | 用户要求 | 3 个业务项目更新 workflow 文件 | smoke 通过，hooks runtime 已诊断 | project smoke/hooks | pass/degraded noted | yes |
| 根三文件 | 同步状态 | 本轮任务 | 当前计划/发现/进度一致 | handoff 可读 | review | pass | yes |

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| TDD red | command | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` after adding tests before implementation | none | none | block | failed as expected: Graphify no-auto-refresh + hooks strict |
| shell/python syntax | command | `sh -n run-workflow-evals.sh && sh -n verify-hooks-runtime.sh && python3 -m py_compile tooling-router.py` | none | none | block | pass |
| base smoke | command | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| workflow eval | command | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | none | none | block | pass |
| starter contract | command | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | none | none | block | pass |
| full profile smoke | command | apply full profile to temp repo then run `verify-workflow-smoke.sh` | none | none | block | pass |
| hooks strict direct regression | command | duplicate Stop command hooks + `--fail-on-duplicate-command-event` | none | none | block | failed as expected with duplicate event evidence |
| diff hygiene | command | `git diff --check` | none | none | warn | pass |
| workflow repo push | command | `git commit` + `git push` | none | none | block | `71fb8b4` pushed to `origin/main` |
| fish_asr sync smoke/hooks | command | `cd /home/lsy/fish_asr && bash .agents/scripts/verify-workflow-smoke.sh && sh .agents/scripts/verify-hooks-runtime.sh --format json` | none | none | warn | smoke pass; hooks degraded: trust unknown |
| kxdjd sync smoke/hooks | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxdjd && bash .agents/scripts/verify-workflow-smoke.sh && sh .agents/scripts/verify-hooks-runtime.sh --format json` | none | none | block | smoke pass; hooks healthy |
| kxslyy sync smoke/hooks | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && bash .agents/scripts/verify-workflow-smoke.sh && sh .agents/scripts/verify-hooks-runtime.sh --format json` | none | none | block | smoke pass; hooks healthy |

## Acceptance Criteria
- [x] hooks runtime strict 参数已实现。
- [x] Graphify run 模式自动执行已被 router 禁止。
- [x] staged sensitive/runtime blocker 有 deterministic eval 覆盖。
- [x] behavior eval 覆盖新增三类负向回归。
- [x] 现有 CI workflow 增加 hooks strict regression。
- [x] README、workflow-details、eval case、总方案文档已同步。
- [x] 最终 diff hygiene / dirty classifier 完成。
- [x] workflow 仓库已提交并推送。
- [x] 3 个业务项目已同步并验证。

## Risks
- 风险：`--fail-on-degraded` 在未 trusted 项目里会阻断。
- 处理：默认仍只诊断；CI/门禁需要时才显式使用 strict 参数。
- 风险：Graphify 工具类被 router run 全部跳过，无法通过 router 运行 Graphify 查询。
- 处理：与现有 policy 对齐，Graphify 只允许 plan / validate 或显式脚本入口；未来若需要 query-only runner，需新增明确工具类而不是复用 refresh。

## Open Questions
- 无阻塞问题。

## Failed Attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-10 | 新增 eval 后先跑 `run-workflow-evals.sh` | 预期失败：Graphify no-auto-refresh 和 hooks strict 未实现 | 补最小实现后重跑 |
| 2026-05-10 | base smoke 新增 router grep | 失败：grep 过窄，代码是通用 disabled class | 改为检查 `RUN_DISABLED_TOOL_CLASSES` |
