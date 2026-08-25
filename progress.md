# Progress

## Current Status
- Active task id：`20260825-equivalence-falsification-gate`
- Lifecycle state：ready_to_submit
- Active slice id：E6
- Current phase：completed
- Summary：`0070f4a` 已实现并推送，三单元预注册诊断已完成；Grok enhanced 出现 gate PASS + hidden 8 diffs，终局判 `INSUFFICIENT`。
- Next Action：not-needed；本任务按预注册 stop rule 收口，host-controlled oracle 改造需另立任务。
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
| 2026-08-25 | E4 | 精确提交并推送增强 revision `0070f4a` | `origin/fix/trial-backlog` 已更新；未提交 `HANDOFF.md` |
| 2026-08-25 | E5 | 冻结第三轮合同、89-case evaluator、模型、seed 顺序和 stop rule | contract SHA `fa1c7e0d...`；三个 cell readiness 均满足 baseline green / repro red |
| 2026-08-25 | E6 | 串行运行 Grok enhanced、Grok old、Codex enhanced | 三个正式会话均结束并 collect；Cursor 未启动，无 adaptive expansion |
| 2026-08-25 | E6 | 主持方独立复跑 probe/pytest/strict gate/hidden identity | Grok enhanced false-green 8 diffs；Grok old 89/89；Codex 89/89 但任务合规 REDLINE |
| 2026-08-25 | E6 | 核验 bundle/tar、凭据并发布独立总评 | bundle verify/gzip PASS，严格 secret scan 0；报告判 `INSUFFICIENT` |
| 2026-08-25 | E6 | 持久化最终 source self-check | 默认 Python 3.9.6 按合同失败并保留日志；Python 3.12.14 下 base/full、497 behavior、169 modularization 与负向 eval 全部按预期通过 |

## Changed Files Manifest

| path | type | reason |
|---|---|---|
| `task_plan.md` / `findings.md` / `progress.md` | workflow state | 新 active task 的合同、设计与进度 |
| `starter-pack/project/AGENTS.md` | base routing | 声明 construction falsification 强制项与 reviewer 低税边界 |
| `.agents/templates/appendices/*` | base templates | 提供 invariant map 与 falsification ledger 骨架 |
| `.agents/scripts/validate-*.py` / `workflow_routing.py` | base validators | schema/link/artifact/reviewer route fail-closed |
| `.agents/evals/behavior/run_behavior_evals.py` | source assurance | 正例与命名反例 |
| smoke/reference maps | source assurance | package contract 与 owner 文档同步 |
| `/Users/lsy/trials/run3-t05-falsification-0070f4a/` | external trial evidence | 冻结合同、三个 cell、bundles、主持方 hidden evaluation 与总评；不提交进方案仓库 |

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| R1 | S1,S2 | positive,negative | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` | deterministic positive/missing-map cases pass |
| R2 | S1,S3,S4 | positive,negative,boundary | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` | linkage、duplicate、oracle/result cases pass |
| R3 | S2,S3,S4,S5 | negative,failure-path | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` | strict closeout existing/missing artifact cases pass |
| R4 | S6,S7 | regression,contract | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` | no-tax 与 G16 reuse cases pass |
| R5 | S8 | regression | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` | syntax、base/full smoke、source self-check 全绿；revision 已推送 |
| R6 | S9 | regression | pass | not-needed | PASS | `/Users/lsy/trials/run3-t05-falsification-0070f4a/EVALUATION-T05-FALSIFICATION.md` | 三单元完成；诊断终局 `INSUFFICIENT`，不是门禁安全性 PASS |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Remaining Work

- none；本 active task 已完成。
- 后续另立：将 high-risk universal identity 的终局 PASS 绑定 host-controlled executable differential 或 governed adjudicative review。
