# Task Plan

## Active Task Snapshot
- Active task id: `20260612-mimo-agent-prompt-p0-p1`
- Current task: `20260612-mimo-agent-prompt-p0-p1`
- User request: 启用多 agent 深度调研后修复 P0/P1，吸收 MiMo-Code / 官方 / 优秀项目实践中对多 agent、提示词设定、工具调用和命令契约有正收益的部分。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 根规则、模板、reviewer packet、campaign artifact、validators、smoke/eval，会影响所有业务项目后续工作流执行。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| MC-A1 | 吸收“提示/命令/工具调用需要合同化”的收益，但不引入 MiMo runtime、模型路由或第二状态源。 | 新增可选 Command Catalog / Command Contract；AGENTS、workflow-details、tooling-map 明确它不是 runner、skill、hook 或授权源。 | smoke + `validate-command-catalog.py` |
| MC-A2 | reviewer finding 必须能追溯到 acceptance / scenario / slice / case class，accepted finding 不能只有泛泛证据。 | role-review packet、validator、campaign artifact、eval fixtures 增加 `linked_slice_id`、`case_class` 和具体 evidence binding。 | behavior eval + role packet validator fixture |
| MC-A3 | review-only / plan-only 轨迹不得用写文件作为 evidence。 | workflow trace consistency validator 拒绝 plan-only / review-only 的 implementation/write evidence。 | behavior eval |
| MC-A4 | closeout 不能写空泛 Next Action，也不能绕过 Execution Loop Health。 | strict closeout 要求可执行 Next Action，并编排 execution-loop-health validator。 | behavior eval + closeout validator |
| MC-A5 | terminology / exact literal preservation 进入按需流程，减少 UI 文案、命令、字段和错误码被模型改写。 | 新增 `terminology.md`，task plan 增加 Exact Literals，AGENTS/workflow-details 增加只在相关任务读取的路由。 | smoke |
| MC-A6 | dynamic agent campaign 的多 reviewer 结果必须保持可审计，不成为执行计划。 | campaign manifest/template 增加 linked ids；campaign validator 检查 accepted role result 的 evidence binding。 | behavior eval |
| MC-A7 | post-review P0/P1 hardening 不能只靠形状检查或宽触发词。 | reject `status=fail + exit_code=0` validator artifacts、undeclared `check_id`、missing evidence file、Markdown URL/path escape、archive summary missing sections；loopback/local verification 和 internal-only terminology 不触发重流程。 | behavior eval + smoke + archive hygiene |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/tooling-map.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/command-catalog.md`
  - `starter-pack/project/.agents/references/terminology.md`
  - `starter-pack/project/.agents/templates/command-contract.md`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/role-review-packet.md`
  - `starter-pack/project/.agents/templates/multi-agent-campaign.md`
  - `starter-pack/project/.agents/templates/campaign-manifest.json`
  - `starter-pack/project/.agents/templates/task_archive.md`
  - `starter-pack/project/.agents/scripts/validate-command-catalog.py`
  - `starter-pack/project/.agents/scripts/validate-role-review-packet.py`
  - `starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py`
  - `starter-pack/project/.agents/scripts/validate-task-archive-hygiene.py`
  - `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - root `task_plan.md` / `progress.md` / `findings.md`
  - `.agents/tasks/20260612-harness-quality-optimization/*` archive
- Out of scope:
  - 引入 MiMo-Code runtime、模型配置、子任务字段、自动执行命令或 inline `!cmd`。
  - 引入 LangGraph / CrewAI / AutoGen / Dynamic Workflow runtime。
  - 让 command catalog 成为 runner、hook、skill、second state source。
  - 修改业务项目、全局 Codex Home、部署配置或真实项目代码。

## Negative Constraints
- 不增加 fast path 默认步骤。
- 不新增第二套 plan / progress / workflow state。
- 不允许 prompt snippet / command contract 授权 repo-write、external-write、deploy、push、DB write、secrets 或 subagent startup。
- 不让 reviewer/campaign 结果替代主 Codex disposition。
- 不把外部项目的 agent/persona/prompt 文案原样复制为默认规则。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| MC-S1 | workflow maintainer | 项目需要可复用提示/命令约定 | 新增 command contract | contract 有 trigger/non-trigger、permission、negative trigger，且不能执行命令或创建状态源 | boundary | MC-A1 | smoke/eval | `validate-command-catalog.py` fixtures | pass |
| MC-S2 | role reviewer | reviewer 输出 accepted finding | 运行 role packet validator | accepted finding 必须带 acceptance/scenario/slice/case 和具体 evidence binding | negative | MC-A2 | behavior eval | unbound accepted finding fixture | pass |
| MC-S3 | workflow trace validator | plan-only/review-only 任务 | evidence 中出现 write/implementation | validator 阻断 write evidence | negative | MC-A3 | behavior eval | plan-only-with-write fixture | pass |
| MC-S4 | task closeout | high/release 或 strict closeout | Next Action 空泛或缺 execution loop health | closeout validator 阻断 | boundary | MC-A4 | behavior eval | vague/missing fixtures | pass |
| MC-S5 | terminology-sensitive task | 需求含命令、字段、UI copy、错误码或翻译 | task plan 填 Exact Literals | workflow 路由到 terminology reference，保留 literal | positive | MC-A5 | smoke | marker assertions | pass |
| MC-S6 | dynamic campaign | 多 reviewer campaign 记录结果 | accepted role result 缺 linked ids 或 concrete evidence | campaign validator 阻断 | negative | MC-A6 | behavior eval | campaign negative fixtures | pass |
| MC-S7 | workflow maintainer | 子 agent 复核发现 validator / wording / archive 漏洞 | 增加反向 fixture 与 smoke marker | 漏洞由确定性 eval/smoke 阻断，且不扩大 fast path | negative | MC-A7 | behavior eval / smoke | post-review hardening fixtures | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| MC-A1 command contracts are optional and safe | MC-S1 | boundary | smoke/eval | catalog/template/validator exist; inline shell/model/subtask rejected | block | pass |
| MC-A2 accepted reviewer evidence binding | MC-S2 | negative | behavior eval | unbound accepted result fails; valid packet passes | block | pass |
| MC-A3 plan-only/review-only no-write evidence | MC-S3 | negative | behavior eval | plan-only-with-write fixture fails | block | pass |
| MC-A4 strict closeout quality | MC-S4 | boundary | behavior eval / closeout validator | vague Next Action and missing Execution Loop Health fail | block | pass |
| MC-A5 exact literals / terminology | MC-S5 | positive | smoke | terminology and exact-literal markers present | block | pass |
| MC-A6 campaign accepted result binding | MC-S6 | negative | behavior eval | missing role links and unbound evidence fail | block | pass |
| MC-A7 hardening gaps remain closed | MC-S7 | negative | behavior eval / smoke | fail+exit0, unknown check id, missing evidence file, markdown path escape, archive missing sections, trigger wording markers | block | pass |

## Execution Table
| slice_id | slice_type | files | action | input | output | acceptance | verify | evidence | independent_checkpoint | parallel_safe | done |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MC-E1 | docs | AGENTS / workflow-details / tooling-map | add optional prompt/command/terminology routing | multi-agent review | safer command contract governance | MC-A1/MC-A5 | smoke | pass | yes | no | yes |
| MC-E2 | technical | validate-command-catalog + templates | add structural validator and skeleton | MiMo prompt/command practice | optional validated contract artifact | MC-A1 | py_compile / behavior eval / smoke | pass | yes | yes | yes |
| MC-E3 | technical | role-review packet + validator | require slice/case/evidence binding | reviewer quality gap | accepted findings become traceable | MC-A2 | behavior eval | pass | yes | yes | yes |
| MC-E4 | technical | workflow trace + closeout validators | reject write evidence in plan/review-only; strict Next Action | over-claim / weak handoff risk | stricter closeout and trajectory checks | MC-A3/MC-A4 | behavior eval | pass | yes | yes | yes |
| MC-E5 | technical | dynamic campaign templates + validator | require role links and concrete accepted evidence | campaign audit gap | campaign remains artifact, not runner | MC-A6 | behavior eval | pass | yes | yes | yes |
| MC-E6 | task-state | root three files + archive | sync active task and archive previous completed task | repo workflow rule | current root state is accurate | all | read-back / validators | pass | yes | no | yes |

## Test Strategy
| item | value |
|---|---|
| Decision | characterization + deterministic regression |
| Applies to | workflow source repo rules/templates/validators/evals |
| Anti-overfit guard | positive fixtures plus negative fixtures for unsafe command contracts, unbound findings, write evidence, missing loop health, vague next action, and invalid campaign role links |

## Evidence Required Before Done
- [x] Read selected multi-agent review outputs and independently裁决 P0/P1 scope.
- [x] `python3 -m py_compile` for changed Python validators/eval runner.
- [x] `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- [x] `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- [x] `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
- [x] `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- [x] `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- [x] `git diff --check`
- [x] root closeout validation after three-file update

## Risks
- Command catalog could become a shadow runner; mitigated by explicit non-goals and validator.
- Stricter reviewer/campaign checks may require existing business projects to update packet fixtures after sync.
- Strict closeout now has more expectations; limited to strict/high-risk closeout, not fast path.
