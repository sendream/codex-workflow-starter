# Progress

## Current Status

- Active task id: `20260725-generic-harness-benchmark-design`
- Lifecycle state: `submitted`
- Archive status: archive-deferred
- Completion scope: v2.4 已通过第五轮独立红队，Phase 0–2 逐任务 TDD 实施计划已完成；未实施 benchmark、schema/fixture、predicate、grader、模型 trial、probation 或存储迁移。
- Next Action: 用户选择 Subagent-Driven 或 Inline Execution，并授权最小实现范围；建议先执行 Task 0–12，在 Phase 1A 结果处重新确认 live model。
- Blocked By: implementation authority；live Phase 1B、跨日 Phase 2、commit、push 还有各自独立授权门。

## Generic Harness Benchmark Design Progress

| step | status | evidence |
|---|---|---|
| external research | pass | OpenAI、Anthropic、Microsoft、Google、Apple、Terminal-Bench/Harbor、SWE-bench、Harness-Bench、Claw-SWE-Bench、AgentDojo 等来源交叉评估。 |
| local experiment comparison | pass | `experiments/workflow-cost/` 三任务、48-trial schema 与结果保持 immutable legacy calibration。 |
| dataset architecture | confirmed | 用户确认 outcome/control 双子集和 20 任务方案 B。 |
| third-party baseline review | pass | 对提交 `90d663b` 的系统评审逐项与本地规格、官方资料和 2026 论文交叉核验。 |
| third-party trajectory review | pass | 对提交 `32a1b37` 的第二轮评审与 HarnessFix v2/官方仓库和本地 v2.1 逐项核验；采纳合同思想，不复制四 Agent Runtime。 |
| third-party evidence audit | pass | 对提交 `6a6de6b` 的第三轮意见与 Who&When、Anthropic Evals、OTel Trace/SDK、SLSA v1.2、NASA、NIST 和本地 v2.2 交叉核验；采纳五个核心阻断项并收窄过重实现。 |
| third-party readiness audit | pass | 对提交 `1d63908` 的第四轮意见逐项与本地 v2.3 核验；采纳四个机器语义阻断项，并按建议删除首批无消费者对象。 |
| calibration-first ordering | confirmed | 用户确认方案 B：先 8-task 仪器校准，不立即实现 20+38。 |
| environment boundary | confirmed | 用户确认离线、本地、Python 主体；首版不引入网络、数据库、GUI 或多语言工具链。 |
| task catalog | confirmed | O01–O12、C01–C08 的独立失败模式已确认。 |
| dev/holdout | confirmed | 13 dev + 7 holdout；留出泄漏后轮换。 |
| grader/telemetry | confirmed | 确定性 outcome 优先、窄语义 grader、分离的质量/安全/成本/infra 指标。 |
| execution protocol | confirmed | 分级运行；正式 20×2×3；配对 AB/BA、冻结变量、停止与推广规则。 |
| architecture/boundary | confirmed | 独立实验包、显式运行、operational/container-enforced 两级隔离，不改 starter pack。 |
| 2026 self-evolution research | pass | 会议、期刊、预印本、官方文档与开源实现按证据强度、局限和采纳/拒绝判断归档。 |
| GHB-Evolve architecture | confirmed | Core+Evolve、六角色、四 split、八 pathology、E0–E4、匹配预算对照、12 hard gates。 |
| measurement validity | confirmed | `K-O01..04`、`K-C01..04`；incumbent/good/bad/no-op/placebo；deterministic/fixed-model lane。 |
| scientific contracts | confirmed | Phase 0–2 只实现四个 Schema、Calibration Contract、Predicate Registry、Crosswalk、最小 ClaimResult 和 local-unsigned Attestation。 |
| arm and category gates | confirmed | Arm Expectation + Manipulation Contract；唯一 Treatment、等价摘要、泄漏 canary、隐藏同构变体；critical task 和 route coverage。 |
| trajectory evidence | confirmed | 观测事实/因果分离、三类 validity、profile-specific coverage、partial order、Redaction/Closure、Golden Graph、MR 和 trace mutation。 |
| evidence to claim boundary | confirmed | Episode/Profile/Claim/Bundle 分别拥有 validity/eligibility；Predicate Registry 和 Crosswalk 机械决定首批有限主张。 |
| statistics/trust | confirmed | Task-level block/log-ratio/bootstrap；provider epoch；概念角色与机械 trust domain 分离。 |
| evolution operation | confirmed | 日常项目不运行 Evolver；telemetry→离线分析→实验室→qualified→probation→显式发布。 |
| observability feeder | confirmed | L0/L1/L2；成功分母、关键事件、无 LLM/网络/源码扫描、普通任务 fail-open。 |
| observability store | confirmed | 每项目 SQLite metadata、内容寻址 artifact、脱敏 export、derived-index 分阶段迁移。 |
| written specs | complete | HTEC v2.4、Calibration-first v2.4、GHB v2.4、evidence review、Observability Store、最终架构和根三文件已对齐。 |
| document integrity | pass | 9 个 Markdown 的相对链接、placeholder、代码围栏、重复标题、v2.4/门禁术语和 `git diff --check` 均通过。 |
| source self-check | pass | `starter-pack/scripts/verify-workflow-self-check.sh` exit 0；含正向/反向 eval、127 个模块化测试、临时 full overlay 和根状态，仅有既有 legacy archive warning。 |
| fifth independent red-team decision | pass | v2.4 无新的 writing-plans 阻断项；要求停止扩充概念体系并转入最小实现。 |
| Phase 0–2 implementation plan | complete | `docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`：Task 0–15、TDD、精确路径/接口、Phase gate、live-run authority 和验证命令已冻结。 |
| implementation | not-started | writing-plan 完成不授予源码实现、commit、push 或 live model 调用。 |

## Authorization Boundary

| item | result |
|---|---|
| workflow source / root state writes | 用户已先授权 Batch 1 / Task 1，后明确要求“完成剩余计划”；可修改 modernization plan 列出的 starter-pack 源码、测试、文档和根三文件。 |
| temporary full overlay | 已在临时目录 `apply-starter-pack.sh --profile full --merge-hooks` 验证；作为 source-level 证据保留。 |
| `/home/lsy/zhendan/oa_sys` | 历史 overlay 事实不构成当前 Task 8.4 授权；本批未重新写入或验证。 |
| global Codex Home / model defaults | unchanged |
| `/home/lsy/kxslyy_2` | unchanged；本批未访问。 |
| `/home/lsy/quant` | 用户授权 full profile 本地试点；同步 207 个 workflow 资产，保留 5 份项目知识 references、.gitignore、业务源码、数据与部署配置。迁移检查、full smoke、项目本地测试和最终 git status 均通过。 |
| Task 9 source-only correction | 修改 base starter-pack validator、behavior eval、coverage map、实验 control verifier/metadata、技术文档与根三文件；既有 controls 绑定 immutable candidate commit，full profile 继承 base，不改 global、业务项目或 Codex Home。 |
| Generic benchmark v2.4 / HTEC / calibration / observability design | 仅更新设计、研究和 authority 文档并同步根三文件；不实现、不安装依赖、不修改 starter pack、历史实验或业务项目。 |
| Harness assurance Phase 0–2 writing-plan | 仅新增实施计划并同步根三文件；未创建 Runner、Schema、Task、运行工件、依赖、分支、commit、push 或模型调用。 |
| branch, worktree, dependency, deploy, commit, push | not performed；本轮“确认”仅授权 writing-plan，不外推实现或发布权限。 |

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | writing-plans |
| Write authorization | plan-and-root-state-only |
| Authorization source | user message: “确认”（接受第五轮红队结论并转入 writing-plans）。 |
| Allowed write scope | `docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md` 与根三文件。 |
| Prohibited actions | starter-pack/runtime/runner/schema/task/grader/model-call/database/business-project/Codex-Home/dependency/commit/push/deploy/external-write/production-data-write。 |
| Finding disposition policy | v2.4-frozen-plan-ready |
| Transition decision | implementation-authority-required |

## Workflow Trace

| step | status | evidence |
|---|---|---|
| v2.4 readiness audit | pass | 四个阻断项均有本地对象、语义和消费者依据；其余建议按首批必需、后置或删除分类。 |
| v2.4 specification sync | complete | HTEC、Calibration、GHB、Observability、最终架构、研究综述与根状态同步，并明确不再扩充架构对象。 |
| v2.4 verification | pass | 文档一致性、snapshot `complete`、两项根 validator、source self-check 和 diff 检查均通过。 |
| fifth red-team disposition | pass | 四个上一轮阻断项全部闭合；无新增阻断，v2.4 冻结并允许 writing-plans。 |
| Phase 0–2 plan drafting | complete | 16 个任务覆盖非阻断清理、合同内核、8 个校准任务、40-Episode Phase 1A、受控 Phase 1B、Phase 2 和最终复核。 |
| scope and plan review | pass | `2026-07-22-harness-workflow-modernization.md` Batch 1 / Task 2；仅处理本仓库 starter-pack 源码、测试、文档与根三文件。 |
| red PTY protocol test | pass | 修复前 source-mode verifier 记录 6 个 stdin-open timeout：planning hook 与 dispatcher 各 3 个 non-Stop 事件。 |
| event-specific payload repair | pass | `planning-hook.py` 新增 `PAYLOAD_EVENTS={"stop"}`；dispatcher 仅 `pre-bash|stop` 调用 `cat`。 |
| lock and guard regression | pass | busy 返回 0 并写 `hook-skipped-busy.last`；stale lock recover；busy lock 下 pre-bash `rm -rf /` 仍为 hardline block JSON。 |
| full smoke wiring | pass | full smoke 运行 protocol verifier；behavior eval 对 temporary applied full fixture 运行同一 verifier。 |
| base source smoke | pass | `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`。 |
| full temporary apply smoke | pass | temporary apply + `git init` + `verify-workflow-smoke-full.sh`；PTY protocol pass。 |
| workflow eval positive and negative | pass | `verify-workflow-self-check.sh --base`：正向 eval 通过；移除 required case 的临时 fixture 返回 `Workflow evals failed: 1 failure(s)`，外层确认预期失败。 |
| task1_closeout_historical | strict-pass | `.agent-state/runs/20260722-b1-hook-protocol-full/manifest.json`；Task 1 已闭环，保留为历史证据。 |
| task2 selector contract red/green | pass | real CLI behavior eval 先暴露否定、累计预算与字段级确认缺口；修复后正反例通过。 |
| task2 fixture and overlay integration | pass | temporary eval fixture、overlay boundary 与 modularization contract 同步验证 selector helper。 |
| task2 implementation audit | pass | helper fixture、旧预算断言、字段级 confirmation、否定边界与 overlay 依赖均已修复，且未发现遗留的高严重度问题。 |
| task2 source self-check positive / negative | pass | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json`：base self-check 通过，临时缺失 required case 的 fixture 如预期失败。 |
| task3 parser contract red/green | pass | 缺模块 red run；9 个单元场景覆盖 complete、partial、conflict、oversize、no-routing、review-only 与 active full hook，全部通过。 |
| task3 full-hook compatibility repair | pass | modularization 回归先暴露 post-bash 的旧 `active_plan_ready` 调用，后暴露空 Routing 表 `None`；均以最小修复和针对性回归闭环。 |
| task3 source self-check positive / negative | pass | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json`：base/full/root-state 通过；缺 `case-11` 的临时 fixture 如预期失败。 |
| task4 validation ownership | pass | `validation-coverage-map.md` 的冻结 inventory 和 invalid-owner fixture 将 package/deterministic/runtime/closeout 主责任分开。 |
| task5 thin context / Gate Cards | pass | anchored Gate Card selection、strict local-skill metadata、缺卡/缺模块负例均由 modularization contract 覆盖。 |
| task6 hook preset and bounded Stop | pass | assist 高频事件收窄；clean Stop 不扫描 source root；raw payload 不进入 telemetry；temporary full overlay runtime smoke 通过。 |
| task7 compatibility and capability cards | pass | current-first/no-merge conflict、card approval/trust/secret/write recovery 负例与 permission-invariance 通过。 |
| task8 measurement governance | pass | per-route config-bound measurement contract 拒绝 root-thread 伪总量、estimated bytes 伪实测、缺 config/negative route、无 target 改善和非法 route cost；缺 telemetry 为 inconclusive。 |
| source-phase closeout | complete | Task 1–8.3 source implementation 已完成审阅修复和最终验证；未把 source fixture 外推为真实成本收益。 |
| Task 8.4 authorization intake | pass | 用户提供 `/home/lsy/quant`、full profile、允许命令、本地数据/生产边界和 rollback owner=lsy。 |
| Task 8.5 independent project pilot | pass | full overlay 以哈希回滚清单同步；迁移检查/full smoke/项目契约测试通过；fast/focused/assured 各 3 次对照记录在 `2026-07-22-quant-full-profile-pilot.md`。 |
| pre-commit P1 hardening | pass | Capability Card scope/expiry/敏感上下文、partial snapshot 的 routing/完成语义和 Stop fingerprint 依赖闭包均先 red 后 green；active migration 的完整文本严格校验保留为独立边界。 |
| Task 9 D8 post-pilot correction | pass | `against` 词内碰撞先在 strict release fixture 下复现，再改为英文词元边界；16 个单信号 strict CLI 与真实重复 waiver 缺 Tooling Gap Debt 的反向路径保留。D8 技术记录明确质量发现、732.331 秒阶段下限和不可得 telemetry。 |
| task_closeout | strict-pass | 所有计划步骤完成；local-only 边界、回滚路径、验证与已知限制已在独立试点记录中明确。 |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high-risk workflow-source Task 2 已进行独立实现审计；未启动受 role-review packet 协议约束的额外只读角色。 |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Runtime-enforced budget | not-needed |
| Input package | not-needed |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | not-needed |

## Execution Loop Health

| item | value |
|---|---|
| exit_reason | completed |
| failed_command_or_tool | `python3 .../run_harness_modularization_evals.py --json` |
| failure_signature | shared parser 迁移先遗漏 full hook `post-bash` 的旧 `active_plan_ready`，随后无 Routing 表使 shared routing helper 返回 `None`；两种 failure signature 均已由新增定向用例覆盖。 |
| retry_count | 2 |
| changed_strategy | yes |
| blocker | none |

## Validation Ledger

| check | status | evidence |
|---|---|---|
| v2.4 document integrity | pass | 9 文件相对链接、placeholder、fence、重复标题、版本/术语和 `git diff --check`。 |
| v2.4 root-state validators | pass | active-task migration 与 knowledge-promotion 均 exit 0；bounded snapshot 为 `complete`。 |
| v2.4 source self-check | pass | 完整 source wrapper exit 0；不外推为业务项目验证，既有 legacy archive warning 保持非阻断。 |
| Phase 0–2 plan integrity | pass | 16 个唯一 Task、四个唯一 Schema 路径、234 个平衡代码围栏、无待填占位符或尾随空白；规范链接均存在。 |
| writing-plan root-state validators | pass | active-task migration 与 knowledge-promotion exit 0；snapshot `source_status=complete`。 |
| writing-plan source self-check | pass | `verify-workflow-self-check.sh` exit 0；127 个 modularization tests 和既有正/反 eval 通过，legacy archive warnings 保持非阻断。 |
| red/green PTY protocol | pass | source-mode verifier 从 6 timeout 变为约 0.3 秒通过；stdin 真实保持打开。 |
| Python and shell syntax | pass | `py_compile`（planning hook、protocol verifier、behavior runner），`sh -n hook-dispatch.sh`，`bash -n verify-workflow-smoke-full.sh`。 |
| base smoke | pass | `verify-workflow-smoke.sh`。 |
| full deployed smoke | pass | temporary full apply 后 full-only smoke，含 verifier。 |
| full eval positive / negative | pass | source self-check base 模式；正向 58 cases，负向 required case missing。 |
| Task 2 CLI behavior and text contract | pass | `run_behavior_evals.py` 覆盖中英文有界否定、ASCII 词边界、字段级 confirmation、initial/current/forecast 输出。 |
| Task 2 modularization and overlay contract | pass | `run_harness_modularization_evals.py --json` 108 tests 全部通过；helper 为 workflow eval、overlay boundary 与 smoke 的显式依赖。 |
| Task 2 source self-check positive / negative | pass | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json`，base self-check 通过且 required-case-missing 反向 fixture 失败被外层确认。 |
| Task 3 snapshot parser contract | pass | `test_current_task_snapshot.py` 9 tests：无写入、完整/partial、冲突、超限、缺省 routing 和 active full hook 路径。 |
| Task 3 modularization and installed-overlay contract | pass | `run_harness_modularization_evals.py --json` 109 tests 全部通过；缺 helper 的 overlay fixture 失败，temporary full fast smoke 通过。 |
| Task 3 full source self-check positive / negative | pass | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json`：base smoke、workflow eval 正向及 required-case-missing 反向、temporary full apply/full smoke、root-state 均通过。 |
| Task 4 coverage ownership | pass | `run_behavior_evals.py`：current frozen inventory 和 invalid/missing primary owner negative fixture。 |
| Task 5–7 modular contracts | pass | Gate Card selection、assist/hook dirty/redaction、current-first compatibility、capability-card permission-invariance 通过。 |
| pre-commit capability-card contract | pass | `run_harness_modularization_evals.py` 的 read-only valid card、scope alias、过期/非法日期、API key/private key/cookie/.env 上下文和 write recovery negative cases 共 127 tests 通过。 |
| pre-commit partial snapshot contract | pass | `test_current_task_snapshot.py` 12 tests 通过；partial state 不提供 risk/impact routing facts，full hook 不可把它报为完成，review-only 路径保持兼容。 |
| pre-commit Stop dependency closure | pass | dirty fingerprint 直接覆盖 `workflow_routing.py`、`markdown_table.py`、`planning-session-catchup.py`；三条 regression 由 modularization suite 覆盖。 |
| Task 8 measurement coverage | pass | `workflow-value-report.py --measurement-result` 的 valid、scope、estimated、missing-config、missing-negative、unavailable telemetry、无 target 改善和非法 route cost cases。 |
| Task 9 red/green waiver parser contract | pass | 新增 release strict fixture 先因 `against` 内的 `again` 假阳性失败；改用英文词元边界后通过，直接词法 oracle 同时确认 `again` 和“再次”仍触发。 |
| Task 9 behavior coverage and negative guard | pass | frozen inventory 已刷新；deterministic behavior 保留“repeated waivers without Tooling Gap Debt”拒绝和 with-debt 通过，并新增 word-internal collision 通过。 |
| Task 9 base/full regression | pass | `verify-workflow-smoke.sh --layer package-contract`、`run-workflow-evals.sh --layer deterministic-behavior` 与临时 Git 项目 full apply/runtime smoke 均退出 0。 |
| Task 9 control binding freeze | pass | `run-workflow-evals.sh` 先暴露 selector-control current candidate digest 与通用 behavior runner 不一致；用四份 control 的 immutable candidate revision 替代当前工作区重算，`verify-modernization-controls.py --format json` 四项通过，candidate-revision tamper 反例被拒绝。baseline、文件集、route 和 measurement 结论未改。 |
| current base package-contract smoke | pass | `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh --layer package-contract`。 |
| current temporary full runtime smoke | pass | 新建临时目录后 `apply-starter-pack.sh --profile full --merge-hooks --hook-preset full`，再运行 `verify-workflow-smoke-full.sh --layer runtime-smoke`；未写入业务项目。 |
| source-fixture control guard | pass | `verify-modernization-controls.py --format json` 通过四份 digest-bound control；最新 12 次 clean Stop source fixture 为 baseline p50 89.926 ms、candidate 42.321 ms，结果明确标为 `inconclusive` for real-task promotion。 |
| final source / state checks | pass | review 修复后的 strict validator、package-contract smoke、deterministic-behavior（127 tests）、snapshot contract（12 tests）、temporary full runtime smoke、`verify-workflow-self-check.sh --all`、control digest verifier 与 `git diff --check` 均通过。 |
| Task 8.5 quant local pilot | pass | old/new overlay 均完成 fast/focused/assured 3 次本地采样；candidate full runtime smoke、active-task migration、`scripts.tests.test_verify_project`（5 tests）和最终 git status 通过。 |

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| B1-R1 | B1-S1 | regression | PASS | PTY stdin remains open | PASS | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | direct planning and dispatcher non-Stop events return within 2 seconds |
| B1-R2 | B1-S1 | contract | PASS | empty-or-valid-JSON stdout oracle | PASS | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | nonpayload dispatcher path does not wait for `cat` |
| B1-R3 | B1-S2 | boundary | PASS | empty / `{` / valid payload | PASS | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | malformed Stop remains fail-soft |
| B1-R4 | B1-S3 | negative | PASS | live/stale PID lock fixtures | PASS | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | busy marker is report-only; stale lock recovers |
| B1-R5 | B1-S4 | regression | PASS | hardline sensitive guard fixture | PASS | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | pre-bash bypasses planning lock |
| B1-R6 | B1-S5 | contract | PASS | temporary full apply and self-check | PASS | `.agent-state/runs/20260722-b1-hook-protocol-full/manifest.json` | deployed root rather than source-tree assumption |
| B1T2-R1 | B1T2-S1 | negative | PASS | real CLI covers Chinese/English bounded negation and `product` word-boundary case | PASS | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | negated signals remain evidence only and cannot escalate routing |
| B1T2-R2 | B1T2-S2 | regression | PASS | explicit/active precedence plus per-field confirmation behavior | PASS | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | prompt candidates are advisory and do not overwrite authority fields |
| B1T2-R3 | B1T2-S3 | contract | PASS | JSON and text independently assert initial/current/forecast budget fields | PASS | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | forecast overage remains visible even when individual stages are below budget |
| B1T2-R4 | B1T2-S4 | contract | PASS | workflow eval, overlay-boundary, smoke and missing-required-case fixture | PASS | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | shared helper is installed and selector remains workflow-reference only |
| B2T3-R1 | B2T3-S1 | contract | PASS | 9-case standalone parser suite verifies tree digest invariant and bounded content digest | PASS | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | parser reads only and does not create state directories |
| B2T3-R2 | B2T3-S2 | negative / boundary | PASS | missing, placeholder/absent id, contradictory id, oversized findings and no-routing fixtures | PASS | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | incomplete sources remain explicit; contradictory id is never selected |
| B2T3-R3 | B2T3-S3 | regression | PASS | active full hook, selector and both validators exercise shared grammar | PASS | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | valid state preserves behavior; two migration omissions have regressions |
| B2T3-R4 | B2T3-S4 | contract | PASS | overlay missing-helper negative case plus temporary full apply/full smoke | PASS | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | installed root has helper before full hook starts |

## Requirement Reconciliation

| check_id | requirement_id / acceptance_id | scenario_id | compared sources | implementation / evidence checked | alignment_status | action / disposition | evidence |
|---|---|---|---|---|---|---|---|
| RC1 | B1-R1/B1-R2 | B1-S1 | modernization plan / full hook code | event contract and PTY return behavior | pass | accept | protocol verifier |
| RC2 | B1-R3/B1-R4 | B1-S2/B1-S3 | modernization plan / dispatcher code | malformed payload and busy/stale semantics | pass | accept | protocol verifier |
| RC3 | B1-R5 | B1-S4 | safety boundary / sensitive guard | busy lock does not suppress hardline block | pass | accept | protocol verifier |
| RC4 | B1-R6 | B1-S5 | profile install contract / smoke and eval | temporary applied overlay executes verifier | pass | accept | full smoke and self-check |
| RC5 | B1T2-R1 | B1T2-S1 | modernization plan / selector contract helper | negation evidence and ASCII word boundaries | pass | accept | Task 2 rerun manifest |
| RC6 | B1T2-R2 | B1T2-S2 | routing authority contract / selector CLI | explicit and active fields precede prompt candidates by dimension | pass | accept | Task 2 rerun manifest |
| RC7 | B1T2-R3 | B1T2-S3 | budget design / JSON and text CLI output | staged estimates, forecast status and compatibility alias | pass | accept | Task 2 rerun manifest |
| RC8 | B1T2-R4 | B1T2-S4 | overlay install contract / workflow eval fixtures | helper copied, required and old-authority semantics protected | pass | accept | Task 2 rerun manifest |
| RC9 | B2T3-R1 | B2T3-S1 | modernization plan / snapshot implementation | bounded bytes, digests and no-write contract | pass | accept | Task 3 source self-check manifest |
| RC10 | B2T3-R2 | B2T3-S2 | partial-state design / deterministic fixtures | missing, placeholder, conflict and oversize behavior | pass | accept | Task 3 source self-check manifest |
| RC11 | B2T3-R3 | B2T3-S3 | consumer migration plan / hook-selector-validator behavior | active valid state compatibility and snapshot metadata | pass | accept | Task 3 source self-check manifest |
| RC12 | B2T3-R4 | B2T3-S4 | overlay contract / full apply smoke | helper is copied, required and exercised after temporary install | pass | accept | Task 3 source self-check manifest |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| real interactive Codex hook session | quant 本地 overlay 已获授权，但运行时 hooks feature flag 仍为 unknown，未将交互式会话当作已验证事实 | quant full runtime smoke、PTY protocol、hooks.json/trust/state-dir 检查 | yes | lsy；feature flag 可用时重跑真实交互会话验证 |

## Historical Modernization Handoff

- 当时后续边界：无进一步实现动作。保留当前 quant full overlay；Task 9 workflow source 未提交或推送。项目同步、回滚、归档、远程验证或业务功能工作均需 lsy 单独授权。
- 后续：每个 cost claim 使用单控制项、逐 route、config-bound telemetry；无 measured token/quality/repair telemetry 时保持 `inconclusive`。D8 后续测量须把 baseline/轻量/assured 配对，并分开报告质量发现和成本。

## Remaining Risks

- `current_task_snapshot.py` 在 36 KB 边界切断多字节 UTF-8 时会把 truncation 误报为 invalid；本轮以压缩根状态恢复 `complete`，脚本修复未获本轮授权，需后续独立 TDD。
- quant 的本地 full runtime smoke wall-time 有 assured 路径改善，但 fast 略慢、focused 持平；没有 token、质量、返工或 all-agent telemetry，不能把本机三次采样当作普遍成本收益。
- protocol verifier 是 Unix PTY 回归，覆盖目标为 full shell hook 运行环境；quant hooks runtime 仍显示 feature flag unknown，因此不是端到端 Codex session 验证。
- `hook-skipped-busy.last` 只说明最近一次忙跳过，不等同于 hook 成本、提醒价值或最终任务完成度遥测。
- selector 的 token 数仍是显式标注的推断估算；在取得模型级 tokenizer/message ledger 前，不能把 forecast 当成账单或精确用量。
- snapshot 是只读兼容层，不自动修复三文件冲突、不成为第二状态源；coverage map 现已明确 primary owner，但 legacy shell secondary 仍是显式兼容审计而非默认验证层。
- `validate-active-task-migration.py` 有意读取完整根状态以执行严格迁移检查；它不能把 bounded snapshot 的 `partial` 当作完成，也不应被改造成默认上下文读取路径。
- quant 保留的是试点时已验证的 full overlay；本次 source pre-commit hardening 尚未自动同步，后续是否同步需重新限定项目写入和验证范围。
- D8 的 732.331 秒只是 P4-R2 可归档命令的下限，未涵盖模型/审阅/前置阶段或所有 agent；不能据此比较总耗时、token 或 ROI。
- 英文词元边界修复只处理已复现的 repeat-signal 词内碰撞；后续新增自然语言信号前仍需有明确的正例和“不应触发”反例，不能恢复裸子串策略。
- selector-control 当前包含通用 behavior runner；既有 controls 现以 immutable candidate revision 隔离后续 runner 改动。若要评估包含该改动的新 selector 候选，必须重新预注册，不能把旧 control 或其成本结论沿用到新源。
