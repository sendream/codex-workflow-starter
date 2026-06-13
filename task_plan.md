# Task Plan

## Active Task Snapshot
- Active task id: `20260613-workflow-bloat-reduction`
- Current task: `20260613-workflow-bloat-reduction`
- User request: 启用多 agent 深度调研完整工作流是否臃肿、是否产生负收益，并在调研后高质量修复优化。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 项目模板、global 模板、full profile hooks/smoke、核心 workflow references、skills 和 code review 规则，会影响后续所有业务项目同步后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| BR-A1 | 用多 agent 从触发权威、smoke/eval 成本、模板体量、动态 agent/CodeGraph 边界视角审查当前工作流臃肿风险。 | 至少四个独立视角形成 findings，并由主 Codex 裁决采用/暂缓。 | multi-agent reports |
| BR-A2 | 收敛跨文件触发口径，避免 references/skills/code_review 反向扩大 `AGENTS.md` gate。 | `AGENTS.md` 增加 Gate Registry / Top-Level Routing；workflow-details 和核心 skills 明确只消费 gate，不新增触发源。 | smoke markers |
| BR-A3 | 降低 full profile Stop hook 的默认检查成本。 | 新增 fast smoke；Stop hook 优先跑 fast smoke；full/base smoke 仍作为显式验证入口。 | fast/base/full smoke |
| BR-A4 | 收紧 Policy-Auto reviewer，避免 assessment 被误读成默认启动多 agent。 | 默认 reviewer count 为 0；只有 capability facts 全部满足才 `Start required=yes`；dynamic-agent plan 同步。 | docs + smoke |
| BR-A5 | 明确 Structural Index / Graphify / CodeGraph 日常边界。 | 记录 Structural Index Decision 不授权 query/refresh/index/watch；full profile 只做 Graphify stale marker。 | docs + smoke/eval |
| BR-A6 | 保持现有验证强度不降低。 | base smoke、workflow eval、full profile temp apply + smoke、syntax、diff check 全部通过。 | validation table |
| BR-A7 | 修复 reviewer assessment S1/S2 边界。 | `explicit-denied` 只能作为用户拒绝的 pre-start non-start；`budget-exceeded` 只作为 post-start incomplete；eval 覆盖正反例。 | behavior eval |
| BR-A8 | 修复 full profile Stop hook S1/S2 可靠性问题。 | stale lock 不会永久跳过 Stop hook；same-second workflow asset change 会被 dirty checker 检出；无 `python3` 时 Stop smoke failure 仍输出 JSON message。 | full profile smoke |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke-fast.sh`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh`
  - `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
  - `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/README.md`
  - `starter-pack/profiles/full/README.md`
  - `starter-pack/global/AGENTS.md`
  - `docs/dynamic-agent-integration-plan.md`
  - root `task_plan.md` / `findings.md` / `progress.md`
- Out of scope:
  - 业务项目同步、commit/push、global Codex Home 修改。
  - 引入 dynamic workflow runner、memory runtime、默认多 agent 编队、live LLM eval 默认 CI。
  - 大拆 `progress.md` 物理模板或改 validator 解析器支持 addenda。

## Negative Constraints
- 不降低 full/base smoke、workflow eval 和 existing validators 的验证强度。
- 不让 fast smoke 取代 base/full smoke 的显式验证职责。
- 不让 `Policy-Auto` 覆盖 system/developer/tool policy。
- 不让 Graphify / CodeGraph 进入 hooks 自动 refresh/index/watch。
- 不创建第二套 workflow state、runner state 或 campaign runtime。
- 不把 Superpowers skill 候选能力写成写入、并行 agent、worktree、commit、push 或部署授权。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| BR-S0 | workflow maintainer | 需要评估当前工作流是否臃肿或负收益 | 启动多个只读子 agent 分别审查 | 主 Codex 收到独立 reports，逐条裁决并修复或记录 deferred | positive | BR-A1 | review synthesis | multi-agent reports | pass |
| BR-S1 | future maintainer | workflow-details 或 skill 需要解释复杂 gate | 读取细则文件 | 看到 Gate Registry / usage boundary 指回 `AGENTS.md`，不扩大触发条件 | positive | BR-A2 | smoke | marker checks | pass |
| BR-S2 | full profile project | Stop hook 发现 workflow dirty | hook dispatch 运行 | 优先执行 `verify-workflow-smoke-fast.sh`，不跑完整 heavy smoke | positive | BR-A3 | full smoke | temp full apply | pass |
| BR-S3 | high/release task | reviewer assessment 为 preferred 但 capability facts 不全 | 记录 reviewer assessment | 不启动 reviewer，写 typed non-start 和 fallback | negative | BR-A4 | docs/eval existing | reviewer assessment fixtures remain passing | pass |
| BR-S4 | structural index task | 只记录 Structural Index Decision | 未明确 mode/授权 | 不自动 query/refresh/index/watch | negative | BR-A5 | smoke/eval existing | Graphify/CodeGraph no-auto checks | pass |
| BR-S5 | workflow maintainer | 收敛补丁已完成 | 运行完整验证套件 | syntax、fast smoke、base smoke、workflow eval、full temp smoke 和 diff check 全部通过 | positive | BR-A6 | validation | command results | pass |
| BR-S6 | release + external-system task | reviewer assessment 记录 typed start result | 用户拒绝 reviewer 或 reviewer 启动后预算耗尽 | validator 区分 pre-start `explicit-denied` 和 post-start `budget-exceeded`，错误组合失败 | negative | BR-A7 | behavior eval | reviewer assessment fixtures | pass |
| BR-S7 | full profile project | Stop hook 和 dirty checker 处于边界条件 | stale lock、same-second asset mtime、无 python3 failure path 出现 | hook 清理 stale lock、dirty checker 检出更新、failure path 输出 JSON systemMessage | negative | BR-A8 | full smoke | temp full apply | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| BR-A1 | BR-S0 | positive | multi-agent reports | independent read-only perspectives reviewed and dispositioned | block | pass |
| BR-A2 | BR-S1 | positive | base smoke | Gate Registry / Routing Notes / skill usage boundary markers | block | pass |
| BR-A3 | BR-S2 | positive | fast/base/full smoke | fast script exists, hook uses it, base/full still pass | block | pass |
| BR-A4 | BR-S3 | negative | smoke + eval existing | default reviewer count 0, capability fact wording | block | pass |
| BR-A5 | BR-S4 | negative | smoke/eval existing | no auto Graphify/CodeGraph hooks/indexing | block | pass |
| BR-A6 | BR-S5 | positive | validation commands | syntax, fast smoke, base smoke, eval, full temp smoke, diff check | block | pass |
| BR-A7 | BR-S6 | negative | behavior eval | explicit-denied yes/no and budget-exceeded yes/no fixtures | block | pass |
| BR-A8 | BR-S7 | negative | full smoke | stale lock, same-second dirty, no-python failure JSON fixtures | block | pass |

## Execution Table
| slice_id | slice_type | files | action | input | output | acceptance | verify | evidence | independent_checkpoint | parallel_safe | done |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BR-E1 | research | subagents | run independent review of bloat and negative ROI | user request | 4 findings sets | BR-A1 | close agents after use | reports received | yes | yes | yes |
| BR-E2 | routing | `AGENTS.md`, `workflow-details.md`, skills | add gate authority and trigger authority boundaries | BR-F1 | reduced trigger drift | BR-A2 | smoke | pass | yes | no | yes |
| BR-E3 | runtime | fast/full smoke scripts and hook dispatch | add fast smoke and route Stop hook to it | BR-F2 | lower Stop hook cost | BR-A3 | fast/base/full smoke | pass | yes | no | yes |
| BR-E4 | reviewer | `code_review.md`, `workflow-details.md`, dynamic plan | add capability fact/default count 0 wording | BR-F4 | safer Policy-Auto semantics | BR-A4 | smoke/eval | pass | yes | no | yes |
| BR-E5 | structural-index | `workflow-details.md`, README | clarify decision vs action boundary | BR-F4 | no auto query/index/watch drift | BR-A5 | smoke/eval | pass | yes | yes | yes |
| BR-E6 | validation | smoke/eval/diff | verify no regression | implementation | evidence complete | BR-A6 | commands | pass | yes | yes | yes |
| BR-E7 | reviewer-validator | `validate-reviewer-assessment.py`, behavior eval, docs | fix explicit-denied and budget-exceeded semantics | BR-F8 | validator matches Capability Fact Rule | BR-A7 | behavior eval | pass | yes | no | yes |
| BR-E8 | full-hook | full profile hook, dirty checker, full smoke | fix stale lock, same-second dirty, no-python failure JSON | BR-F9 | Stop hook reliability improved | BR-A8 | full temp smoke | pass | yes | no | yes |

## Test Strategy
| item | value |
|---|---|
| Decision | deterministic workflow regression |
| Applies to | workflow source repo, starter-pack base/full/global templates |
| Anti-overfit guard | both fast and full smoke run; behavior eval suite unchanged and passing; full profile temp apply exercises installed layout |

## Evidence Required Before Done
- [x] Multi-agent independent research from gate authority, smoke/eval cost, template bloat, dynamic agent/CodeGraph boundary perspectives.
- [x] Shell syntax checks for changed scripts.
- [x] `verify-workflow-smoke-fast.sh`.
- [x] `verify-workflow-smoke.sh`.
- [x] `run-workflow-evals.sh`.
- [x] temp full profile apply + fast/full smoke.
- [x] `git diff --check`.
- [x] root closeout validation after this three-file update.
- [x] reviewer assessment explicit-denied / budget-exceeded RED->GREEN behavior eval.
- [x] full profile stale lock / same-second dirty / no-python failure JSON RED->GREEN smoke.

## Risks
- `AGENTS.md` remains above 28 KiB soft budget, although below hard line/byte limits. Further slimming should happen via future structural split, not by weakening rules.
- `progress.md` physical addenda split remains deferred; current patch prevents additional bloat but does not shrink the existing large template.
- Fast smoke only covers hook-safe quick checks; maintainers must still run base/full smoke after workflow changes.
