# Progress

## Current Status
- Active task id：`20260825-equivalence-falsification-gate`
- Lifecycle state：in_progress
- Active slice id：E4
- Current phase：validation
- Summary：base 已实现 cross-linked invariant + independent falsification 门禁；497 项 behavior expectations、base smoke 与临时 full apply/runtime smoke 已通过。
- Next Action：复核最终 diff，精确暂存并提交推送增强 revision；随后预注册第三轮诊断。
- Blocked By：none

## Worklog

| time | slice | action | result |
|---|---|---|---|
| 2026-08-25 | E1 | 复核第二轮报告与现有 equivalence/reviewer validators | 确认缺口是 author-only prose witness；既有 Role Reviewer result 已支持 falsification attempts |
| 2026-08-25 | E1 | 冻结 invariant map + falsification ledger 双表设计 | executable differential 与 governed reviewer 二选一；只有 reviewer mode 打开 G16 |
| 2026-08-25 | E2 | 实现 Construction Invariant Map、Equivalence Falsification Ledger 与 cross-link/artifact 校验 | prechange-differential 和 role-reviewer 两种 oracle 均 fail-closed；closeout/migration 透传 artifact existence 校验 |
| 2026-08-25 | E2 | 将 role-reviewer ledger 路由接入既有 G16 assessment/result | reviewer oracle 复用治理包；prechange differential、bounded-by-suite 与非保持任务不新增 reviewer 税 |
| 2026-08-25 | E3 | 扩充 deterministic behavior eval 与 smoke 冻结库存 | Python 3.12 下全部 497 expectations 通过；新增缺表、孤儿、重复 ID、无效 oracle、非 PASS、缺 artifact 正反例 |
| 2026-08-25 | E4 | 运行 base smoke 及临时 full profile apply/runtime smoke | 全部通过；global 未改，full 从 base 继承 |
| 2026-08-25 | E4 | 运行 source self-check，修正根任务显式场景引用后完整复跑 | source links、contract、base/installed smoke、497 behavior expectations、169 modularization tests、预期反向 eval、full profile 与根状态全部通过 |

## Changed Files Manifest

| path | type | reason |
|---|---|---|
| `task_plan.md` / `findings.md` / `progress.md` | workflow state | 新 active task 的合同、设计与进度 |
| `starter-pack/project/AGENTS.md` | base routing | 声明 construction falsification 强制项与 reviewer 低税边界 |
| `.agents/templates/appendices/*` | base templates | 提供 invariant map 与 falsification ledger 骨架 |
| `.agents/scripts/validate-*.py` / `workflow_routing.py` | base validators | schema/link/artifact/reviewer route fail-closed |
| `.agents/evals/behavior/run_behavior_evals.py` | source assurance | 正例与命名反例 |
| smoke/reference maps | source assurance | package contract 与 owner 文档同步 |

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| R1 | S1,S2 | positive,negative | pass | not-needed | BLOCKED | pending | deterministic positive/missing-map cases pass；等待最终 revision evidence |
| R2 | S1,S3,S4 | positive,negative,boundary | pass | not-needed | BLOCKED | pending | linkage、duplicate、oracle/result cases pass；等待最终 revision evidence |
| R3 | S2,S3,S4,S5 | negative,failure-path | pass | not-needed | BLOCKED | pending | strict closeout existing/missing artifact cases pass；等待最终 revision evidence |
| R4 | S6,S7 | regression,contract | pass | not-needed | BLOCKED | pending | no-tax 与 G16 reuse cases pass；等待最终 revision evidence |
| R5 | S8 | regression | pass | not-needed | BLOCKED | pending | syntax、base/full smoke 与最终 source self-check 已通过；等待 revision commit/push |
| R6 | S9 | regression | pending | not-needed | BLOCKED | pending | third round not preregistered |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Remaining Work

- E4：复核 diff，提交并推送增强 revision。
- E5-E6：预注册并执行第三轮最小诊断。
