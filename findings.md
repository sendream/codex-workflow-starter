# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260809-stage-d-e4-screen-shadow`
- 当前状态：e2 terminal；e3 historical-only/locked；e4 Task 4 implementation/review complete
- Authority：Task 5 local zero-model implementation authorized；external actions remain gate-blocked；Provider/model calls=0
- Task 0 independent rereview round 2：`PASS`（Critical 0 / High 0 / Medium 0）
- 当前权威事实仅来自根三文件；历史归档不是 current authority。

## Current Findings

| id | finding | severity | disposition | evidence / required closure |
|---|---|---|---|---|
| F110 | ledger 将 attempt 数量直接作为模型调用 cap，会错误禁止合法 pre-invocation replacement，也不能精确证明 counted-call 上限 | S1 | closed / Task 1 independent max review PASS | `attempt_record_count` 与 `conservative_model_call_count` 已分离；Screen<=40、Generation<=41、per-slot attempt/replacement 和 crash recovery 均有机械负例 |
| F111 | 只把 e4 dormant API 标成 locked 不能阻止旧 e3 public path 在 Task 1–8 被调用 | S1 | closed / Task 1 independent max review PASS | packet issuer/public coordinator/live boundary 共享 earliest global lock；e3/e4 在 permit/ledger/Adapter/Popen 前拒绝；e3 永久 locked |
| F112 | Task 9 若在 unlock 前重算摘要，最终代码编辑会使 source/runtime/materials/readiness/manifest/Test Receipt 立即 stale | S1 | design-reviewed / future Task 9 | unlock 是最后一次代码编辑；随后从 post-unlock tree 重算全部摘要，fixture 位于 runtime closure 外；full suite/compile/validators 后只 review post-unlock commit |
| F113 | 根三文件均超过 snapshot 的 36KB 上限，使 `source_status=invalid/partial` 且 lifecycle/risk/impact 不可依赖 | S1 | closed | 完整旧根状态按 `4cdefb9` 原文机械归档；根三各<36KB，显式 high/external-system/current lifecycle，snapshot complete；14/14/14 保持 |

## Current Decisions

| decision_id | decision | reason |
|---|---|---|
| D15 | ledger 保存 attempt 与 conservative model-call 两个独立守恒量 | pre-Popen failure record 不等于模型调用，crash/orphan 又必须保守计数 |
| D16 | Task 1 建立覆盖 e3/e4 的 global external-execution lock | 单靠 e4 dormant flag 无法关闭旧 e3 live entry |
| D17 | Task 9 unlock 是最后代码编辑，派生摘要全部 post-unlock | reviewer 必须绑定实际最终 tree，而非 unlock 前 tree |
| D18 | 根状态瘦身，旧状态以完整 Git-bound archive 保留 | current snapshot 有 36KB/文件硬上限，历史不能继续挤占当前 authority |

## Current Blockers

- Task 1 已完成 global lock、ledger、per-trial evidence 与 dormant Receipt v3，并由隔离 max reviewer 判定 `PASS`（Critical 0 / High 0 / Medium 0）。
- Task 4 arm-specific decision contract 已由独立 max review 收口；Task 5 dormant generation/schema authority 正在实施，后续 dormant wiring 与 final unlock 尚未实现。
- push、host/Home、Authority、Canary、Screen admission/permit、Screen40 均未授权、未执行。
- Provider backend/epoch unavailable；只能设计 short-lived operator risk acceptance，不支持 freshness/identity claim。
- Formal execution、M1/M2、DEP、probation、WorkBuddyBench/Evolver、production 全部 blocked。
- 未提供真实业务项目路径；未来 Screen shadow 不能称为真实业务生产试点。

## Reboot Facts

- Active task：`20260809-stage-d-e4-screen-shadow`
- Current phase：Task 4 implementation/review complete；Task 5 local zero-model implementation authorized / in progress。
- Current candidate：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`，仅书面 candidate。
- Current authority：`Task 5 implementation-authorized / external-actions-gate-blocked / model-calls=0`。
- Next safe action：执行 Task 5 dormant generation/schema authority 与 historical parser TDD，并在 commit 后交独立 generation reviewer；未通过不得进入 Task 6。

## Historical provenance

- 完整旧 `task_plan.md`、`findings.md`、`progress.md` 机械归档于
  `docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`。
- Archive base：`4cdefb915d263e2d072b6a87d653253da8c167d4`。
- Archive authority：`historical-only / non-current / non-authorizing`。
- GHB R1–R6、F1–F109、E1–E5、D1–D14、历史 reviews/validation/ledger/handoff 均在归档 payload 与 base
  Git blobs 中逐字节保留；本文件不重新解释其时点结论。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| Stage-D e4 Screen shadow contract | defer | updates | deferred | reviewed e4 design and implementation plan | independent-plan-review | after separately authorized implementation evidence | `progress.md` Final Evidence Ledger | plan findings are not stable starter/global knowledge；owner: main Codex |
