# Progress

## Current Status

- 当前阶段：Successor e2 Canary 前硬化（Screen/Formal 继续阻塞）
- Active task id：`20260805-ghb-stage-d-pre-canary-hardening`
- Lifecycle state：`in_progress / phase1b-blocked / e2-not-authorized`
- Template scale：compact
- Current focus：E2H38 已修复 Authority 探针把私有 Ledger 不可读误编码为 `<unavailable>` 的问题；E2H25 真实 Completion Authority 部署证据仍未提供
- Next Action: 保持 e2 Canary blocked；当前代码与 `356/355/1` 证据已推送到 `32493b15b9279ce345c7ee29e12bb454f42f4b7d`，下一步做 fresh source-bound 复核；随后由 operator 提供真实跨 UID/GID Authority 原始部署证据，再进行“代码 + 外部证据”的最终复核。两步完成前不调用 Provider、不重试历史 e1、不运行 Screen/Formal
- Blocked By：e1 已 terminal；Provider Epoch 不可验证；e2 仍 `prepared-not-authorized`；真实外部 Authority 尚未部署，且部署证据尚未绑定到 live authorization boundary

## Completed

- 脱敏失败 taxonomy 和 Adapter/Coordinator Ledger 字段。
- `gpt-5.6-sol/high`、Generation、Manifest、Authorization、Bridge、Permit 精确绑定。
- 相位化一次性授权：Canary → Screen → Formal，带 scope digest、nonce 和 predecessor 证据。
- 授权 scope digest 覆盖 pre-live review 证据；bridge 底层拒绝非当前 Sol/high route。
- endpoint/configuration/resource 运行时合同重新计算，拒绝内容漂移。
- 零模型 Route Readiness（resolved CLI/Node、bounded Provider Home/config/model/effort/Sandbox）。
- 独立 Transport Canary、报告自洽 Digest 和 Screen admission gate。
- Provider stderr 超限立即终止 process group；旧 Terra route 在 bridge 边界也被拒绝。
- 新 Generation 模板、根状态压缩、历史文件归档和第三方审核交接。
- 非机密 Canary 材料模板、草案校验器和执行前硬停止清单。
- 当前提交对应的外部 pre-live intake 与独立 reviewer 交接要求。
- 用户已确认 Transport Canary scope；该决定不等于可执行 permit。
- 独立审查发现的材料校验 fail-open 已修复，并增加合同语义、token accounting、generation、schedule、hard-stop 和空 authorization 回归。
- Provider Epoch/Catalog 现在是带 availability/source 的条件证据；Canary 可记录 unavailable，
  Screen/Formal 仍要求 available Epoch 或未来的等价 drift bundle。
- profile_validity 与 phase authorization window 已分离；Canary 授权窗口最长 24 小时且一次性。
- 历史 fresh source-bound review 曾绑定 review checkout `130abea` / runtime `f985ddc` /
  `sha256:11524dfa…`；仅覆盖旧本地运行边界，不能替代当前 `1c4c332` review。
- 历史 `f985ddc` 路径将 `model_digest_kind=route-contract` 限制为 Canary，并保留 `global_m0=false`、`attestation=false`；当前 e2 继续继承这些边界。
- 历史提交 `3120356` 仅新增 runtime-only Canary admission 的 test-only 回归，未改变当时的 Stage-D runtime source closure；该提交当时为 `200/200 PASS`，不代表当前计数。
- 独立 source-bound reviewer 对 `f985ddc` route-contract/Canary-only closure 的历史结论为 `PASS`；该结论不覆盖当前 e2 运行链。
- 授权前对 review record 做了 schema-normalization：顶层字段已闭合，`validate_canary_prelive_review`
  通过，当前 review digest 为 `sha256:9f9207ff…`；这仍是非授权本地证据。
- 新独立复核对 `fa051ff` 返回 FAIL/NO-GO；已用 TDD 修复授权窗口、Endpoint/Runtime 合同语义、外层可执行摘要、持久 nonce registry，以及 Authorized Adapter 的 phase-start/source recheck gate；Screen/Formal 暂时继续硬阻断。
- 历史 e1 Generation 曾获得一次、且仅一次 Transport Canary 授权；该授权已消费，e1 调用返回 `provider/unknown_nonzero_exit`、return code `2`，同代已 terminal，不重试；当前 e2 未授权、未调用 Provider。
- 历史 e1 Canary 记录：`attempt_count=1`、`model_call_count=1`、`passed=false`；没有生成 M0/Attestation，也不为当前 e2 提供授权。
- Canary 结果仅保留脱敏字段和摘要：`docs/evidence/20260804-ghb-stage-d-transport-canary-result.json`；原始 provider stdout/stderr 未进入仓库。
- 失败报告已补齐执行时间、授权 scope digest、nonce digest、不可重试标记、诊断闭合状态、验证源码 digest 和历史投影来源 digest；原始报告只作为摘要来源，不被重新解释为 provider 证明。
- 同一 Experiment Generation 的失败现在写入私有原子终止记录；即使更换 nonce、permit 或 root，也不能在同代再次调用。
- 终止记录的脱敏副本已纳入 `docs/evidence/20260804-ghb-stage-d-generation-termination.json`。
- Canary admission 现在在 authority-owned 的唯一状态根上原子获取 generation lease；packet 不能通过更换 replay registry root 绕过同代终止锁，并覆盖跨 root 回归。
- 历史报告与终止记录现在有版本化 projection、独立公开 source-record preimage、当前 verifier/source digest 和双向 provenance 重建校验。
- 失败分类采用闭合 stage/code/retryability registry；终止记录的三个 UTC 时间戳均进行类型、格式和顺序校验。
- Successor e2 已贯通 `authorization`、`manifest`、`route_readiness` 和 live Canary admission；e1 仅保留为历史/撤销 Generation。
- Receipt rehydration 现在从 canonical report 重建，不接受 receipt 自报 `passed`、return code 或 failure 字段；对应伪造失败报告为成功 receipt 的负向测试已加入。
- Receipt consumption marker 现在写入 authority-owned、digest-keyed registry；复制 receipt/report/source 到另一目录不能重置一次性消费状态。
- Authority root 由 OS operator home 解析，不受 `HOME` 或 packet 路径控制，并检查 root 权限与父链安全性。
- 上一轮 max 独立进度审查结论为 `NO-GO`：本地实现验证通过，但根状态仍有 review 目标和活动 Generation 链接漂移；这些问题已在本轮状态修订中处理，等待对当前 checkout 的下一次精确复核。
- 已新增闭合 OpenAI network policy：精确 `codex exec -c` allowlist、policy digest、configuration/materials/manifest drift 校验，以及 Host-owned egress guard。live bridge 缺少 guard 即 fail-closed，并统一使用 `--unshare-net`；Guard 只接受 `CONNECT api.openai.com:443`，本地合同不等于 Provider 已验证。
- 针对 `eda1e30` max review 的本地修复已完成：Guard close/receipt/SNI 计数和 proxy worker/connection/byte/time 上限、bwrap fake-upstream/wrong-SNI/IPv4/IPv6/UDP 直连负向矩阵、真实本地 Codex credential-boundary 零模型 probe、当前 run manifest 与严格根状态 gate 均已加入；随后 E2H13–E2H38 继续以 TDD 收口，当前冻结命令为 `356 discovered / 355 executed / 1 skipped`，runtime/evidence binding 为 `c7b7562d`，等待推送后的独立复核。
- 上一轮独立 max 审查为 `NO-GO`：外部 Completion Authority 尚未部署，旧证据闭包和 clean-clone 复核此前不成立；E2H21 已修复本地跨 UID/GID 权限模型，新的 source-bound 复核仍待完成。
- E2H17/E2H21 已在代码和聚焦测试中收口：成功 Receipt 绑定 completion marker、lease digest 和 report digest；进程内 Authority 不能通过公开安装入口，reservation 在 Adapter 前执行，commit/abort 具备幂等协议；服务端要求 allowlisted client UID/GID，socket 使用 `0660`，客户端固定校验 peer UID/GID；真正的不同 UID 服务部署与跨进程证据仍未配置。
- E2H18 已完成：历史 Generation 测试不再读取 ignored `.agent-state`，改用 tracked fixture；E2H19 已加入 GHB 专用 canonical readiness manifest，绑定 implementation/runtime commit、Stage-D source digest、route-readiness/run-manifest digest、测试数、credential boundary 和非授权状态。
- readiness/test receipt 已进一步绑定当前 Stage-D source closure、测试树、Runner、净化环境和稳定化输出摘要；旧 ancestor source digest 会被拒绝。当前 Receipt 为 v2，记录 `356/355/1`，skip 原因为冻结最小 PATH 下未暴露 Codex 探针。材料草稿路径只做无凭据结构校验；运行时路径必须显式调用 host-artifact validator。
- 已实现外部 Completion Authority 部署合同、零模型 synthetic probe、跨 UID/GID/拒绝矩阵接口和 blocked 证据；该实现仍未获得真实部署资格，且 max 审查发现身份字段和 PASS 证据来源需先修复。
- E2H22 已完成本地修复：服务端 socket/peer 使用独立 service UID/GID，客户端 allowlist 与当前进程使用独立 client UID/GID；合同拒绝身份复用，并由测试锁定构造参数。
- E2H23 已完成本地修复：Authority probe 只接受带 digest 的 typed raw fact leaf；状态由叶子重算，拒绝裸 `pass`、状态伪造和不完整 rejection matrix；readiness 现在重新执行 Authority evidence verifier。该证据仍是本地结构证明，不等于可信 operator 部署。
- E2H24 已完成本地修复：`verify_authority_deployment_binding()` 作为单一 bundle 校验入口，contract/evidence digest 同时进入 manifest、authorization scope 和 live admission；无 passing external bundle 时 admission 继续 fail-closed。
- E2H31 已接收并校验用户提供的非机密 endpoint 合同，canonical digest 为 `sha256:0206942bb879ba6f366bf59d5c6d0fb44afcedb7430e300820aa0766cae21044`；Provider Epoch/Catalog 明确为 unavailable，仍只允许作为 Canary 条件证据，不能支持 Screen/Formal。
- E2H32 已由独立 `gpt-5.6-sol + max` 子代理只读核验本地 Codex CLI：版本 `0.146.0`、Python/CLI/bridge 摘要、network/egress policy 摘要和受控 Home 摘要均已写入材料；原始 Home 的额外 `tmp` 目录未被绑定，材料改用仅含允许文件的临时受控快照，凭据内容仍排除。
- E2H27 已完成本地修复：Completion Authority Attestation 使用独立签名域和派生密钥，challenge 一次性消费并绑定 ledger head；Attestation body 绑定 contract/evidence/source/runtime，live admission 通过外部服务重新验证，不接受任意 payload 或通用 completion 签名。
- 最新本地 runtime 提交为 `c7b7562dee370dd5e947a290416fa795d79da878`，Stage-D source closure 为 `sha256:fb03662c0241437b27178e12ebe12ab9b0f2573472d5c10fc46b1da778c61528`；测试回执同样绑定该 runtime commit，冻结测试为 `356 discovered / 355 executed / 1 skipped`，readiness 为 `prepared-not-authorized`、Provider calls=0、三阶段授权均 false。
- 最新隔离 `gpt-5.6-sol + max` code-only review 已针对远端 `0bbc1901…` 完成：本地材料/回执绑定 `PASS`，总体 `NO-GO`；E2H25/F50/F51 仍因真实外部 Authority 工件缺失而阻断。

## Validation

| command | result | evidence |
|---|---|---|
| Stage-D unittest discovery | PASS (`356 discovered / 355 executed / 1 skipped`) | `tools/ghb_phase1b/tests/` |
| `python3 -m compileall -q tools/ghb_phase1b` | PASS | local command output |
| `git diff --check` | PASS | local command output |
| runtime/Authority closure comparison | PASS / unchanged | `tools/ghb_phase1b` closure |
| benchmark test harness comparison | changed (test-only, 2 files) | `experiments/generic-harness-benchmark/tests/` |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS | `/tmp/ghb-final-self-check.log` |
| synthetic + host-only Sol/high Route Readiness | PASS, `model_call_count=0`, network policy string/contract check only | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| source-bound pre-live review | 最新 code-only max review：本地修复通过、总体 NO-GO；E2H25/F50/F51 外部工件缺失 | `docs/evidence/20260805-ghb-stage-d-e2-i2-review-handoff.md` |
| historical e1 Sol/high Transport Canary | FAIL（一次、不可重试；bridge/CLI `provider/unknown_nonzero_exit`，return code 2） | `docs/evidence/20260804-ghb-stage-d-transport-canary-result.json` |
| Local Codex materials canonical validation | PASS（configuration/resource/runtime 摘要与 closed materials 校验；Provider calls=0） | `docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md` |

## Current gate state

- e1 Canary：历史上已运行一次并失败；同代已终止，不重试。
- e2 Canary：未运行、未授权；仅有零模型 host-only readiness。
- 新 40-trial Screen：未运行。
- Formal：Screen 前置条件未满足，阻塞。
- M1/M2/WorkBuddyBench/Evolver/Production：未建立或未开始。
- e2 live endpoint-only egress：Guard、worker/connection/byte/time quota、wrong-SNI、fake-upstream、IPv4/IPv6/UDP 直连矩阵已在本地验证；上一轮 max review 为 NO-GO，Canary 继续阻断。
- 当前主要剩余项：operator 提供真实不同 UID/GID Authority 部署、fresh raw fact/ledger/restart/rejection 工件，并将可信 bundle 绑定到 live authorization boundary；在此之前不得进入 e2 Canary。

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| External execution boundary | external-live-blocked |
| Write authorization | task |
| Authorization source | user standing authorization for current active task and repository path |
| Allowed write scope | `tools/ghb_phase1b/`, `docs/evidence/`, `task_plan.md`, `progress.md`, `findings.md` |
| Prohibited actions | Provider/API call, credential read, production, external-write, business-code-write；Authority deployment evidence must be operator-supplied |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | preferred |
| Reason | external-system / security / release-risk |
| Authorization scope | task |
| Authorization source | user message explicitly requesting a gpt-5.6-sol + max independent review; standing opt-in for this task |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | Codex subagent |
| Model policy | `gpt-5.6-sol` |
| Reasoning effort | max |
| Timeout policy | review-incomplete / reviewer-timeout |
| Runtime-enforced budget | hard-timeout + hard-turn-limit + hard-file-limit |
| Input package | `.agent-state/runs/20260805-stage-d-max-review/role-review/security/` |
| Packet validator status | pass |
| Packet validator command | `starter-pack/project/.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/20260805-stage-d-max-review/role-review/security --risk-tier high --strict --require-result` |
| Packet validator exit code | 0 |
| Packet validator artifact | `.agent-state/runs/20260805-stage-d-max-review/role-review/security/packet-validator.json` |
| Packet retention | retained-during-active-task |
| Durable review summary | `docs/evidence/20260805-ghb-stage-d-max-progress-review.md` |
| Review focus | mixed / security / release-risk |
| Secret handling | metadata-only / redacted |
| Verdict | `NO-GO` |
| Disposition | accepted |
| Fallback | not-needed |

## Reviewer Start Authority

| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | user message requesting the independent gpt-5.6-sol + max reviewer |
| Scope | read-only reviewer |
| Active task id | `20260805-ghb-stage-d-pre-canary-hardening` |
| Run ID | `20260805-stage-d-max-review` |
| Repo path | `/home/lsy/code/codex-workflow` |
| Authorized roles | security / release / qa / mixed |
| Max reviewers | 1 |
| External model allowed | yes-with-standing-opt-in |
| Expires | active task completion |
| Runtime policy status | allowed |
| Runtime-enforced budget | hard-timeout + hard-turn-limit + hard-file-limit |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| mixed | preferred | `.agent-state/runs/20260805-stage-d-max-review/role-review/security/` | mixed / security / release-risk | NO-GO | accepted | E2H17–E2H19 fixed-locally; fresh remote confirmation pending |

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| local-stage-d-contracts | S-local | contract | PASS-local | `353/352/1` local test receipt; compile; diff-check; tracked readiness manifest | BLOCKED | `docs/evidence/20260805-ghb-stage-d-e2-readiness-manifest.json` | 本地合同通过，但独立审核仍阻断外部 Endpoint/Canary 主张 |
| runtime-immutability | S-scope | boundary | PASS-local / review-pending | `git diff --check`; runtime/Authority closure; local binding `f6996eb` | BLOCKED | `findings.md` | F50/F51 及真实 E2H25 证据仍需完成 |
| route-readiness | S-zero-model | permission-deny | PASS-local | zero-model readiness artifact; model_call_count=0; bounded-home credential probe | BLOCKED | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` | readiness 不是 Canary 授权；独立复核仍待完成 |
| e2-pre-canary-hardening | S-hardening | failure-path | PASS-local / review-pending | `356/355/1`; fake-upstream; credential probe; canonical readiness/manifest + machine test receipt | BLOCKED | `docs/evidence/20260805-ghb-stage-d-e2-readiness-manifest.json` | F50/F51、真实部署证据和新的 source-bound 复核前禁止 Canary |
| e2-transport-canary | S-canary | permission-deny | MISSING | `report: current gate state` | BLOCKED | `docs/evidence/20260805-ghb-stage-d-network-policy-hardening.md` | e2 未授权、未运行；不得读取凭据或调用 Provider |
| screen-formal-gate | S-screen-formal | permission-deny | MISSING | coordinator state; no authorization | BLOCKED | `task_plan.md` | Screen/Formal 继续硬阻断 |

## Handoff

- Current runtime implementation commit：`c7b7562dee370dd5e947a290416fa795d79da878`
- Current pushed HEAD：`32493b15b9279ce345c7ee29e12bb454f42f4b7d`（本地与 `origin/main` 一致）
- 旧 route-contract review 绑定 `f985ddc` / `sha256:11524dfa…`，已标为历史参考，不能替代当前 `1c4c332` reviewer。
- Current implementation source digest：`sha256:fb03662c0241437b27178e12ebe12ab9b0f2573472d5c10fc46b1da778c61528`
- Network policy digest：`sha256:704b7e76950276961b0b14b4eda527f4b1a1a80852b8d0523a263b0d0dc34fbe`
- Egress guard digest：`sha256:bc782238899d159dc1f74721a1204c1757a3bea74618fdd1d070261204e7612d`
- Historical route-contract review record（non-authorizing）canonical digest：`sha256:9f9207ffa45220e0e652aa2a486afe5177565151a9b49ac5e8afef09758eb828`
- Conditional provider evidence spec：`docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Canary materials template：`docs/evidence/20260804-ghb-stage-d-canary-materials-template.json`
- Canary materials contract：`docs/evidence/20260804-ghb-stage-d-canary-materials.md`
- External pre-live intake：`docs/evidence/20260804-ghb-stage-d-canary-prelive-intake.md`
- Canary scope decision：`docs/evidence/20260804-ghb-stage-d-canary-scope-decision.md`
- Previous Source-bound I2 review：`docs/evidence/20260804-ghb-stage-d-prelive-review-g10.md`（因实现变更已 stale）
- External material intake：`docs/evidence/20260804-ghb-stage-d-canary-external-material-intake.md`
- Local Codex CLI intake：`docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md`
- Runtime intake review：`docs/evidence/20260804-ghb-stage-d-runtime-intake-review.md`
- Review handoff：`.superpowers/sdd/20260804-ghb-stage-d-live-gate-hardening-review.md`
- Sol/high e2 Generation：`docs/evidence/20260804-ghb-stage-d-sol-high-generation-e2.md`
- Sol/high e1 historical terminal：`docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Terra historical Screen：`docs/evidence/20260804-ghb-stage-d-screen-r2.md`
- Test receipt：`docs/evidence/20260805-ghb-stage-d-test-receipt.json`，当前冻结命令计数 `356/355/1`，receipt `sha256:5f70b97ffd7cd2d8eb7a304003a2110db8249df0259afe478330884b93eb5cc0`；readiness `sha256:847bebf62f629d2352c80910cf32b01586fc8afa5cd318acd8ca3df22570ab72`、run `sha256:59a2faf28e8396e58d32b67fd7d4e2b2b9858163a428190d7f5a17bc4c49a219`，保持 `prepared-not-authorized`、0 Provider calls、三阶段授权均 false。
- Remaining：必须先获得 operator 的真实 Authority 部署证据并把它绑定到 live authorization boundary，再进行“代码 + 外部工件”复核；即使代码 review 局部通过，也不能授权 e2 Canary。Screen/Formal/M0/Attestation 继续阻断。

完整历史进度保留于 [`docs/history/progress-20260804.md`](docs/history/progress-20260804.md)。
