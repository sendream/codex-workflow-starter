# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260809-stage-d-e4-screen-shadow`
- 当前状态：e2 terminal；e3 historical-only/locked；e4 Task 8 implementation/review complete
- Authority：Task 8.6 docs review round0 FAIL Critical/High/Medium=`1/2/1`；docs fix round1 authorized/in progress；implementation and Task 9 blocked；external actions gate-blocked；Provider/model calls=0
- Task 0 independent rereview round 2：`PASS`（Critical 0 / High 0 / Medium 0）
- 当前权威事实仅来自根三文件；历史归档不是 current authority。

## Current Findings

| id | finding | severity | disposition | evidence / required closure |
|---|---|---|---|---|
| F110 | ledger 将 attempt 数量直接作为模型调用 cap，会错误禁止合法 pre-invocation replacement，也不能精确证明 counted-call 上限 | S1 | closed / Task 1 independent max review PASS | `attempt_record_count` 与 `conservative_model_call_count` 已分离；Screen<=40、Generation<=41、per-slot attempt/replacement 和 crash recovery 均有机械负例 |
| F111 | 只把 e4 dormant API 标成 locked 不能阻止旧 e3 public path 在 Task 1–8 被调用 | S1 | closed / Task 1 independent max review PASS | packet issuer/public coordinator/live boundary 共享 earliest global lock；e3/e4 在 permit/ledger/Adapter/Popen 前拒绝；e3 永久 locked |
| F112 | Task 9 若在 final source switch 前重算摘要，最后源码编辑会使 source/runtime/materials/readiness/manifest/Test Receipt 立即 stale | S1 | design-reviewed / future Task 9 | source eligibility switch 是最后源码编辑；随后从 post-switch tree 重算全部摘要，fixture 位于 runtime closure 外；full suite/compile/validators 后只 review post-switch commit |
| F113 | 根三文件均超过 snapshot 的 36KB 上限，使 `source_status=invalid/partial` 且 lifecycle/risk/impact 不可依赖 | S1 | closed | 完整旧根状态按 `4cdefb9` 原文机械归档；根三各<36KB，显式 high/external-system/current lifecycle，snapshot complete；本轮 successor acceptance 后 16/16/16 |
| F114 | 旧 Task 9 混合 source switch 与 deployed authority-state change，但 Task 1 lock/ledger closed schema 只接受 dormant/null anchor、无 active-state API，真实 different-UID Authority 又在 Task 12；因此 Task 9 不具备后者的安全前置与文件白名单 | S1 | closed in plan / Task 8.5 runtime implemented；Tasks 8.6/9/12–13 pending | 插入 local-only Task 8.5；Task 9 仅 source eligibility；Task 12 才发布 Authority state；Task 13/15 每 seam 固定验证且每 ledger transition 外部提交 |
| F115 | 首版 Task 8.5 production publish/verify API 接受 caller-supplied `CompletionAuthority`，synthetic fake 可穿过同一入口，形成 self-authorizing seam | S1 | closed in implementation through `afa9f3b` | production API 不接受 Authority/UID/head/transport；内部固定 concrete client+pinned socket peer UID；private test seam 产物 `test_only=true` 且 production 恒拒绝；duck/subclass/fake/sameUID/caller-head 全部负测 |
| F116 | 只在 ledger transition 前静态重验 Task 12 head，无法抵抗完整本地 rollback，也没有把 before/after state 与 attempt/permit/root/receipt 外部提交 | S1 | closed in implementation through `afa9f3b` | Task 12 initial release 与每次 reserve/start/commit/close 使用 prepare/commit/local-publish frozen transaction；Authority head 每次推进；五个 crash window 只允许 exact saved core/final candidate recovery |
| F117 | round1 transaction 在 commit 前要求 final after bytes/self digest，但 next head 直到 commit 才返回，形成 after→candidate→head→after 的不可实现循环 | S1 | closed in implementation through `afa9f3b` | proposed-after core 无任何 Authority head/token/final self/final bytes；prepare 独立 previous-head 参数并持久返回 token+reserved head；final bytes/self/candidate 在 commit 前 fsync；commit 只能推进到同一 head且不能改 bytes；五窗口恢复闭合 |
| F118 | round2 同时宣称 proposed-after core head-free，又把 expected previous external head 列为 core 字段，导致 prepare tuple 与 head-smuggling 负测边界含混 | S2 | closed in implementation through `afa9f3b` | prepare 输入中的 expected previous head 仅为 core 外独立参数；Authority durable record 绑定 `(expected_previous_head, core_digest)`；core 拒绝 previous/current/reserved/next 任一 head；final candidate 通过 token/digest 继承并显式绑定 previous+reserved heads/core/final bytes+self |
| F119 | round3 把 active raw lock/ledger before bytes 放入 nominally recursively no-head core，但 active bytes 自身含 previous/current Authority head，导致 core 声明仍不可同时满足 | S2 | closed in implementation through `afa9f3b` | raw exact before bytes 仅作为独立 fsync journal siblings；core 只含 exact `lock_before_bytes_digest` / `ledger_before_bytes_digest` opaque SHA-256 scalars；recovery 重算并核对 core/candidate，raw embedding、digest drift、nested head smuggling 均负测拒绝 |
| F120 | Task 8.5 fix5 的反射式 owner fingerprint 只沿 direct `co_names`/same-module helpers 编码部分 immutable globals，nested global constant mutation 可不改变 digest | S1 | open / successor design authorized | Task 8.6 不再猜 Python 语义 closure；exact 13-path production source bytes 逐项 SHA-256 并进入 closed canonical record，任一 nested constant/source byte mutation 改变权威 digest |
| F121 | direct Python bootstrap 进入 package code 前可由 `sitecustomize` 预载 ambient regular `tools`，包内 root insertion/canonical path check 为时已晚 | S1 | open / successor design authorized | 无参 shell launcher 在任何 Python package parsing 前清空环境并 exec `/usr/bin/python3 -I -S` canonical physical CLI；真实 sitecustomize/ambient tools marker 负测必须为 0 |
| F122 | Task 8.6 round0 仍把 digest reader 放在 project module，CLI 在 digest branch 前设置 `__package__` 并 import Authority owners，实际会执行 excluded `ghb_phase1b/__init__.py`、`generation_contract.py` 或 poisoned pyc | S0 | open / docs fix round1 in progress | reader/record/digest branch 移入 CLI pre-`__package__` stdlib-only region；普通 CLI imports 延后；excluded init/generation/pyc markers 必须全为 0 且 direct/module 缺 inherited fds 拒绝 |
| F123 | 13-path closure 把 `authorization.py`、`live_boundary.py`、`coordinator.py` 同时声明 Task 8.6 zero-diff 与 Task 9 必改 selector，gate 自相矛盾 | S1 | open / docs fix round1 in progress | 10 immutable owners 对 Task8.6 zero diff；3 selectors 只允许 exact reviewed Task9 diff；freeze 绑定 baseline digest、selector diff digest、post-switch digest，不要求两个 tree digests 相等 |
| F124 | launcher 只传 physical path，未跨 exec 固定 root/CLI/shell/interpreter object identity，ancestor/path 或 interpreter symlink target 可在检查后替换 | S1 | open / docs fix round1 in progress | 冻结 Linux shell/python real targets；继承 shell/root/python/CLI fds 与 dev/ino；CLI 从 `/` 和 root fd 在全部读取后重遍历每级 ancestor/component/leaf 并重验 interpreter target |
| F125 | leaf 在确认 regular file 前以 blocking read-only 打开，FIFO 负例可永久等待，破坏 fail-closed/zero-side-effect gate | S2 | open / docs fix round1 in progress | leaf exact `O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC`，先 fstat regular+nlink1 后 read；FIFO/device/socket 负测有硬 timeout 且 marker/effect=0 |

## Current Decisions

| decision_id | decision | reason |
|---|---|---|
| D15 | ledger 保存 attempt 与 conservative model-call 两个独立守恒量 | pre-Popen failure record 不等于模型调用，crash/orphan 又必须保守计数 |
| D16 | Task 1 建立覆盖 e3/e4 的 global external-execution lock | 单靠 e4 dormant flag 无法关闭旧 e3 live entry |
| D17 | Task 9 source eligibility switch 是最后源码编辑，派生摘要全部 post-switch | reviewer 必须绑定实际最终 tree；source qualification 不改变 authority state |
| D18 | 根状态瘦身，旧状态以完整 Git-bound archive 保留 | current snapshot 有 36KB/文件硬上限，历史不能继续挤占当前 authority |
| D19 | 采用方案 A，独立插入 Task 8.5 | 先用 local-only TDD 补齐 active-state/monotonic-anchor 协议，最短且可独立 review，不提前接触真实 Authority |
| D20 | 三层权威分离：source eligibility ≠ authority-state release ≠ one-time permit | Task 9/12/13 分别承担源码资格、部署态 release、首次 Canary 执行权限；防止任一 PASS 被越级解释 |
| D21 | earliest seam 固定验证 current anchor；ledger reserve/start/commit/close 各自外部提交并推进 head | 初始/只读 anchor 不能覆盖 stale/rollback/Authority unavailable 或本地 state rollback |
| D22 | production Authority 只允许固定 concrete client；synthetic seam 私有且 production 拒绝其产物 | 防止 caller 通过 Protocol/fake/head 参数自证 authorization |
| D23 | local transition 必须先取得 Authority reserved head，再提交绑定 exact before+final after 的 candidate，最后发布预计算 bytes | 外部 head 成为 rollback-resistant state machine；Authority committed/local unpublished 只能 exact replay，不能重算 |
| D24 | prepare 在 final bytes 前持久保留唯一 next head；commit 只确认并推进该 head | 消除 current-head/self-digest fixed point，同时保留 pre-commit exact candidate 与 byte-identical recovery |
| D25 | proposed-after core 不含任何 Authority head；previous head 在 prepare 输入中只进入独立参数/durable tuple，随后进入 final candidate | 分离业务 after-core 与 Authority chain input，避免 core schema 自相矛盾并使 head-smuggling oracle 精确 |
| D26 | raw exact before bytes 是 core 外的 durable journal siblings；core 与 final candidate 只绑定其 exact SHA-256 digests | active before state 可含 Authority heads；digest-only core 保持递归 no-head，同时 recovery 仍可对 byte-identical before state fail closed |
| D27 | 采用 Task 8.6 successor A：fixed protocol-owner source closure + pre-import isolated launcher；拒绝 B reflection 与 C manifest | source bytes 是 owner authority，避免不完备语义遍历和手写镜像漂移；launcher 把信任建立提前到 package parsing 前 |
| D28 | Task 8.6 使用 exact ordered 13 paths、canonical JSON/SHA-256、CPython 3.12、descriptor-relative nofollow regular single-link complete reads；具体 pre-import branch、nonblocking flags 与身份重遍历由 D29–D32 收紧 | 让 Task 9 可独立重算 byte authority，并对 ambient import、symlink/hardlink、FIFO/short-read/path replacement fail closed |
| D29 | digest authority 内聚到 `authority_deployment_cli.py` 的 pre-package stdlib-only branch；ordinary CLI project imports 全部后移 | 直接 script 才能在任何 project init/import/pyc 前计算；把 reader 放在 package module 会先执行被排除代码 |
| D30 | Task 9 gate 拆为 10 immutable zero-diff + 3 selector exact reviewed diff，并绑定 baseline/selector-diff/post-switch 三个 digest | closure 既能冻结协议 owner，又允许 Task9有意 source selector switch；baseline/post-switch 分别绑定且不要求相等 |
| D31 | launcher contract 冻结 Linux `/bin/sh` 与 `/usr/bin/python3` real targets，跨 exec 继承 shell/root/python/CLI descriptors | open object identity 而非 pathname 文字抵抗 launcher→Python 窗口替换；full rewalk 关闭 ancestor/leaf drift |
| D32 | closure leaf 在 fstat 前以 NONBLOCK/NOFOLLOW/CLOEXEC 打开 | special file rejection 不得阻塞或泄露 fd 到后续 exec，regular-file判定后才读取 |

## Current Blockers

- Task 1 已完成 global lock、ledger、per-trial evidence 与 dormant Receipt v3，并由隔离 max reviewer 判定 `PASS`（Critical 0 / High 0 / Medium 0）。
- Task 8 cross-layer mutation matrix 及 fix round 已由独立 max review 收口（Critical/High/Medium=`0/0/0`）。
- 首轮独立 Task 9 前置审查 FAIL（Critical/High/Medium=`1/2/1`）已确认 dormant/null-anchor 冲突；方案 A 已写入。
- 方案 A 首版 docs 独立 review FAIL（Critical/High/Medium=`2/1/2`）：caller-injectable Authority 与静态 anchor
  check 不闭合，Task 8.5 owner/Task 9 scope/traceability/stale scan 不完整；本 round1 docs fix 已按上述 closed
  production boundary 与 external transition transaction 修订。
- round1 docs rereview FAIL（Critical/High/Medium=`0/1/0`）：next head 在 commit 后才返回却被要求进入 commit 前
  final bytes/self digest；round2 已改为 core→durable prepare reservation→final bytes→commit same head。
- round2 docs rereview FAIL（Critical/High/Medium=`0/0/1`）：head-free core 仍列 expected previous head；round3 已将
  previous head 移为 prepare 独立参数并闭合 prepare tuple/final candidate。
- round3 docs rereview FAIL（Critical/High/Medium=`0/0/1`）：active raw before bytes 自带 previous/current heads 却
  仍被放入 recursively no-head core；round4 改为 raw sibling + digest-only core，并经独立 max rereview `PASS 0/0/0` 收口。
- Task 8.5 已实施至 fix5 `afa9f3b`；最终 review 保留 2 High（nested global constant、pre-parse sitecustomize），
  fix-loop breaker 已关闭，旧 reflection/bootstrap 不能成为 Task 9 gate。
- Task 8.6 仅 docs planning 已授权；必须先取得 docs review `0/0/0` 才能实施，再取得 implementation review
  `0/0/0` 才能重启 Task 9。e3/e4 authority lock 仍 closed，真实 Authority release 只允许在未来 Task 12。
- Task 8.6 docs round0 verdict FAIL `1/2/1` 已接受：pre-import authority、Task9 10+3 partition、cross-exec fd/
  ancestor/interpreter identity、nonblocking special-file rejection 均须在 docs fix round1 收口并独立 rereview。
- push、host/Home、Authority、Canary、Screen admission/permit、Screen40 均未授权、未执行。
- Provider backend/epoch unavailable；只能设计 short-lived operator risk acceptance，不支持 freshness/identity claim。
- Formal execution、M1/M2、DEP、probation、WorkBuddyBench/Evolver、production 全部 blocked。
- 未提供真实业务项目路径；未来 Screen shadow 不能称为真实业务生产试点。

## Reboot Facts

- Active task：`20260809-stage-d-e4-screen-shadow`
- Current phase：Task 8.6 docs review round0 FAIL `1/2/1`；docs fix round1 authorized/in progress；Task 9 blocked。
- Current candidate：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`，仅书面 candidate。
- Current authority：`Task8.6-docs-planning-authorized / implementation-not-authorized / external-actions-gate-blocked / Authority-socket-host-model-actions=0`。
- Next safe action：提交 Task 8.6 docs fix round1 并完成 independent rereview `0/0/0`；不得在 rereview 前实施，不得在 implementation review
  `0/0/0` 前进入 Task 9 source freeze，更不得把 source qualification 当作 Authority release。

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
