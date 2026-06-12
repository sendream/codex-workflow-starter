# Task Plan

## Active Task Snapshot
- Active task id: `20260612-quant-pilot-closeout-hardening`
- Current task: `20260612-quant-pilot-closeout-hardening`
- User request: 基于 quant 试点复审结果，高质量修复工作流的 closeout / evidence / archive / docs fact drift 缺口。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack validators、templates、references 和 eval，会影响后续所有业务项目的任务收口和证据门禁。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| QP-A1 | 提交/推送后的三文件状态不得继续写“未提交/等待提交”。 | 新 post-commit closeout validator 能拒绝 Git 已同步但三文件仍处于 pre-commit 状态。 | behavior eval / script smoke |
| QP-A2 | active Run ID 必须有顶层 `.agent-state/runs/<run_id>/manifest.json`。 | `validate-task-closeout.py` 会验证 task_plan/progress 中声明的 Run ID，而不只验证 ledger 里碰巧引用到的 run。 | behavior eval |
| QP-A3 | Verification Matrix 不能在 Final Evidence Ledger PASS 后仍写 pending/planned。 | `validate-traceability.py --strict-trigger` 拒绝 matrix/evidence/status 与 ledger 的状态漂移。 | behavior eval |
| QP-A4 | 已实现能力不能继续被 docs/tests 固化为 future work。 | 新 docs fact drift validator 支持结构化表检查 future-work phrase 是否仍存在。 | behavior eval / validator-map |
| QP-A5 | 新归档和 run manifest 规则在文档里更明确，旧归档只 legacy-warn。 | templates / validator-map / workflow-details 说明 closeout 后归档、manifest 和 legacy 策略。 | smoke / rg audit |
| QP-A6 | 占位 Run ID、表头和 Trace ID 不能被当成 run manifest。 | `validate-task-closeout.py` 忽略 `optional / 待填写`、`trace_id` 和表头，但继续检查具体 Run ID。 | behavior eval |
| QP-A7 | docs fact drift 只能扫描项目根内当前文档/测试路径。 | validator 拒绝 `..`、绝对越界路径、`.agent-state`、历史归档和结构索引输出；`deferred/accepted-stale` 需要证据。 | behavior eval |
| QP-A8 | Workflow Trace 不能把“不可交付”误判成可交付决策。 | ship-check planned + negative delivery wording passes；positive delivery decision still blocks stale trace。 | behavior eval |
| QP-A9 | 具体 reviewer input package 不能没有主 Codex disposition。 | started/preferred reviewer 有具体 input package 时必须有 Role Review Summary disposition。 | behavior eval |
| QP-A10 | Matrix / ledger 不能按自然语言描述交集匹配。 | `A1 login smoke` 不会误匹配 `A2 login smoke`；描述型 matrix id 仍可匹配短稳定 id `A1`。 | behavior eval |
| QP-A11 | `Run Evidence` 表中的具体 `run_id` 必须有顶层 run manifest。 | `browser-smoke` 这类表格 run id 缺 `.agent-state/runs/browser-smoke/manifest.json` 会 fail。 | behavior eval |
| QP-A12 | post-commit closeout 不误杀正向完成文案，也不泄露完整状态文本。 | “已提交并推送 / no uncommitted changes remain” pass；输出只保留 count/hash。 | behavior eval / code review |
| QP-A13 | Workflow Trace 能识别模板标准 Run Evidence 列。 | `tool / command`、`manifest / artifact` 中的 pass evidence 能阻断 stale planned trace。 | behavior eval |
| QP-A14 | 说明性负向样例里的 run path 不能被当成当前证据。 | Requirement / scenario prose 可描述 `.agent-state/runs/browser-smoke/manifest.json` 缺失；只有证据字段和结构化 Run ID 触发 manifest gate。 | behavior eval |
| QP-A15 | closeout 只能从证据列抽 run manifest，不能从计划/风险描述抽。 | `required_checks`、`unresolved_risk` 和表头不触发 run manifest；`Validation.evidence` 会触发缺失 manifest 失败。 | behavior eval |
| QP-A16 | docs fact drift 必须拒绝常见生成/运行目录和 dot-prefixed broad glob。 | `./**/*.md`、`dist` 等扫描路径会失败；明确文档/测试路径仍可用。 | behavior eval |
| QP-A17 | post-commit closeout 可要求 upstream 同步，且正向完成文案不泄露原始状态文本。 | `--require-upstream-synced` 能拒绝未推送本地提交；正向输出不包含原始完成句。 | behavior eval |
| QP-A18 | 当前任务证据不得把本地 `/tmp` 日志冒充持久 artifact；新增脚本也要做空白检查。 | `progress.md` 标注 `/tmp` 为 not-persisted local verification log；未跟踪新增脚本纳入 whitespace scan。 | validation |
| QP-A19 | blocking Verification Matrix 行必须有匹配的 Final Evidence Ledger id。 | strict traceability 拒绝 matrix `QP-A4 ...` 被 ledger `QP-A4-stale` / `QP-A4-clean` 旁路。 | behavior eval |
| QP-A20 | ship-check delivery decision 不能被普通 test pass 或英文负向结论误判。 | `delivery recommendation=no/not ready/blocked` 不算交付通过；旧 Run Evidence `command / check`、`result` 仍能检测 stale trace。 | behavior eval |
| QP-A21 | `post_commit_closeout=blocked` 不能通过 closeout，`not-needed` 不应被 standalone validator 误杀。 | closeout 拒绝 blocked trace；standalone post-commit validator 接受 no commit/push claim。 | behavior eval |
| QP-A22 | Git 型业务项目同步时 Graphify / CodeGraph 派生输出必须进入本地 exclude，而不是诱导修改 tracked `.gitignore`。 | `apply-starter-pack.sh` 会写入 `/graphify-out/`、`**/graphify-out/`、CodeGraph 规则到 `.git/info/exclude`；业务项目 smoke 通过且 Git 项目无 staged overlay。 | script syntax / business sync audit |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-post-commit-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-traceability.py`
  - `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py`
  - `starter-pack/project/.agents/scripts/validate-doc-fact-drift.py`
  - `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/references/{validator-map,workflow-details}.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - root `task_plan.md` / `progress.md` / `findings.md`
- Out of scope:
  - 修改 quant 或其他业务项目。
  - 补写 quant 历史归档。
  - 引入 dynamic runner、live LLM eval、默认 CodeGraph index。

## Negative Constraints
- 不让 post-commit validator 变成普通 pre-commit gate；它只在提交/推送后或明确 closeout 阶段使用。
- 不让 docs fact drift validator 自动猜项目语义；必须由任务表格给出 phrase / scan paths。
- 不让 legacy archive / legacy run 缺口阻塞当前 fast path。
- 不删除或重写现有 validators 的兼容路径。
- 不让 docs drift validator 读取项目根外、运行证据、历史归档或结构索引派生产物。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| QP-S1 | closeout validator | git HEAD/upstream 已同步，progress 仍写 stale pre-commit wording | run post-commit validator | fails with stale pre-commit status | negative | QP-A1 | behavior eval | fixture | pass |
| QP-S2 | closeout bundle | task_plan declares Run ID but only child smoke manifest exists | run task closeout validator | fails missing active run manifest | negative | QP-A2 | behavior eval | fixture | pass |
| QP-S3 | traceability validator | Verification Matrix evidence/status is pending but ledger PASS | run strict traceability | fails matrix/ledger drift | negative | QP-A3 | behavior eval | fixture | pass |
| QP-S4 | docs drift validator | implemented capability table points to a stale future-work phrase still in docs/tests | run docs drift validator | fails with stale phrase path | negative | QP-A4 | behavior eval | fixture | pass |
| QP-S5 | docs drift validator | future-work phrase has been removed or disposition is not-needed | run docs drift validator | passes | positive | QP-A4 | behavior eval | fixture | pass |
| QP-S6 | closeout bundle | progress contains placeholder Run ID and Run Evidence table headers only | run task closeout validator | passes without checking placeholder/table-header manifests | boundary | QP-A6 | behavior eval | fixture | pass |
| QP-S7 | docs drift validator | scan path uses `../`, `.agent-state`, or deferred without evidence | run docs drift validator | fails path/waiver boundary | negative | QP-A7 | behavior eval | fixture | pass |
| QP-S8 | workflow trace validator | Ship Check says `不可交付` while trace remains planned | run workflow trace validator | does not treat negative wording as pass decision | boundary | QP-A8 | behavior eval | fixture | pass |
| QP-S9 | reviewer assessment validator | high task records concrete role-review input package but no Role Review Summary | run reviewer assessment validator | fails missing disposition summary | negative | QP-A9 | behavior eval | fixture | pass |
| QP-S10 | traceability validator | matrix row `A1 login smoke`, ledger row `A2 login smoke` PASS | run traceability validator | passes without cross-matching shared words | boundary | QP-A10 | behavior eval | fixture | pass |
| QP-S11 | task closeout validator | `Run Evidence` table contains concrete `browser-smoke` run_id without manifest | run task closeout validator | fails missing run manifest | negative | QP-A11 | behavior eval | fixture | pass |
| QP-S12 | post-commit validator | progress says `已提交并推送；no uncommitted changes remain` | run post-commit validator | passes | positive | QP-A12 | behavior eval | fixture | pass |
| QP-S13 | workflow trace validator | standard Run Evidence `tool / command=ship-check` has pass while trace planned | run workflow trace validator | fails stale trace | negative | QP-A13 | behavior eval | fixture | pass |
| QP-S14 | task closeout validator | Requirement Contract prose mentions `.agent-state/runs/browser-smoke/manifest.json` as a negative example | run task closeout validator | passes without requiring example run manifest | boundary | QP-A14 | behavior eval | fixture | pass |
| QP-S15 | task closeout validator | `required_checks` mentions planned run path; `Validation.evidence` mentions missing run path | run task closeout validator | planned path is ignored, Validation evidence is checked | boundary / negative | QP-A15 | behavior eval | fixture | pass |
| QP-S16 | docs drift validator | scan path is `./**/*.md` or generated/runtime dir | run docs drift validator | fails broad/generated scan path | negative | QP-A16 | behavior eval | fixture | pass |
| QP-S17 | post-commit validator | local branch has unpushed commit under `--require-upstream-synced`; positive wording appears in status text | run post-commit validator | fails unsynced upstream and redacts positive raw wording | negative / positive | QP-A17 | behavior eval | fixture | pass |
| QP-S18 | source workflow validation | changed scripts include untracked new Python files and `/tmp` verification logs | run py_compile / whitespace scan and record not-persisted reason | scripts pass and local logs are not represented as durable artifacts | boundary | QP-A18 | validation | command | pass |
| QP-S19 | traceability validator | blocking Matrix rows use base id while ledger uses suffixed ids | run strict traceability | fails missing matching Final Evidence Ledger row | negative | QP-A19 | behavior eval | fixture | pass |
| QP-S20 | workflow trace validator | Ship Check has test pass plus delivery recommendation no/not-ready/blocked | run workflow trace consistency | does not treat ordinary pass as delivery pass | boundary | QP-A20 | behavior eval | fixture | pass |
| QP-S21 | workflow trace validator | legacy Run Evidence uses `command / check` and `result=pass` | run workflow trace consistency | fails stale planned trace | negative | QP-A20 | behavior eval | fixture | pass |
| QP-S22 | task closeout / post-commit validator | Workflow Trace says post_commit_closeout blocked, or not-needed with no commit claim | run closeout / standalone post-commit validator | blocked fails; not-needed passes | negative / positive | QP-A21 | behavior eval | fixture | pass |
| QP-S23 | starter pack sync | Git business project protects tracked `.gitignore` while smoke requires Graphify / CodeGraph excludes | run apply-starter-pack full sync | local `.git/info/exclude` receives Graphify / CodeGraph rules; tracked `.gitignore` remains clean | boundary | QP-A22 | sync audit | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| QP-A1 post-commit stale status | QP-S1 | negative | behavior eval | post-commit validator rejects stale closeout state | block | PASS: behavior eval |
| QP-A2 active run manifest | QP-S2 | negative | behavior eval | task closeout validates declared Run ID manifest | block | PASS: behavior eval |
| QP-A3 matrix/ledger drift | QP-S3 | negative | behavior eval | traceability validator rejects pending/planned matrix after PASS | block | PASS: behavior eval |
| QP-A4-stale | QP-S4 | negative | behavior eval | doc fact drift validator rejects configured stale future-work phrase | block | PASS: behavior eval |
| QP-A4-clean | QP-S5 | positive | behavior eval | doc fact drift validator passes removed phrase and not-needed rows | block | PASS: behavior eval |
| QP-A5 docs/templates consistency | not-needed | boundary | smoke / rg audit | validator-map and templates mention new gates without fast-path expansion | block | PASS: smoke / workflow eval |
| QP-A6 placeholder Run ID | QP-S6 | boundary | behavior eval | closeout ignores placeholders/table headers while validating concrete run IDs | block | PASS: behavior eval |
| QP-A7 docs path boundary | QP-S7 | negative | behavior eval | docs drift rejects path escape, generated/runtime paths, and evidence-free deferred rows | block | PASS: behavior eval |
| QP-A8 negative ship-check wording | QP-S8 | boundary | behavior eval | workflow trace does not false-positive on `不可交付` | block | PASS: behavior eval |
| QP-A9 reviewer summary disposition | QP-S9 | negative | behavior eval | reviewer assessment rejects concrete input package without Role Review Summary | block | PASS: behavior eval |
| QP-A10 stable ID matching | QP-S10 | boundary | behavior eval | traceability does not match unrelated rows by shared description words | block | PASS: behavior eval |
| QP-A11 Run Evidence table manifest | QP-S11 | negative | behavior eval | closeout validates concrete Run Evidence run_id manifests | block | PASS: behavior eval |
| QP-A12 positive post-commit wording | QP-S12 | positive | behavior eval | post-commit closeout accepts completed/submitted wording | block | PASS: behavior eval |
| QP-A13 standard Run Evidence columns | QP-S13 | negative | behavior eval | workflow trace reads `tool / command` and `manifest / artifact` columns | block | PASS: behavior eval |
| QP-A14 non-evidence run path prose | QP-S14 | boundary | behavior eval | closeout ignores explanatory run paths outside evidence fields | block | PASS: behavior eval |
| QP-A15 evidence-field extraction | QP-S15 | boundary / negative | behavior eval | closeout ignores planned `required_checks`/risk text and checks `Validation.evidence` | block | PASS: behavior eval |
| QP-A16 docs drift path denylist | QP-S16 | negative | behavior eval | docs drift rejects dot-prefixed broad glob and generated/runtime dirs | block | PASS: behavior eval |
| QP-A17 upstream/redaction closeout | QP-S17 | negative / positive | behavior eval | post-commit validator checks upstream sync and redacts raw positive wording | block | PASS: behavior eval |
| QP-A18 temp log / untracked script hygiene | QP-S18 | boundary | validation | progress marks `/tmp` logs as not-persisted and changed Python scripts pass whitespace scan | block | PASS: py_compile / whitespace scan |
| QP-A19 matrix/ledger id linkage | QP-S19 | negative | behavior eval | traceability rejects blocking matrix row without matching ledger id | block | PASS: behavior eval |
| QP-A20 ship-check and legacy run evidence | QP-S20, QP-S21 | boundary / negative | behavior eval | workflow trace rejects stale legacy Run Evidence but ignores negative delivery recommendation | block | PASS: behavior eval |
| QP-A21 post-commit blocked/not-needed | QP-S22 | negative / positive | behavior eval | closeout rejects blocked post_commit trace; standalone validator accepts not-needed no-claim trace | block | PASS: behavior eval |
| QP-A22 local exclude sync hygiene | QP-S23 | boundary | script syntax / business sync audit | apply script writes graphify/codegraph local excludes and does not require tracked `.gitignore` changes in Git projects | block | PASS: smoke / business sync audit |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| root three files | reset active task | quant audit findings | accurate current task state | all | read-back | root three files updated | yes |
| behavior evals | add failing fixtures | quant S1/S2 gaps | deterministic regressions | QP-A1-QP-A4 | behavior runner | pass | yes |
| validators | implement narrow checks | failing fixtures | passing regressions | QP-A1-QP-A4 | py_compile / eval | pass | yes |
| templates/docs | expose gates | new validator behavior | future projects can use gates | QP-A5 | smoke / rg | pass | yes |
| validation | run required commands | completed diff | verified workflow source | all | smoke / eval / diff | pass | yes |
| starter sync script | add graphify local excludes | business sync audit finding | Git projects no longer need tracked `.gitignore` pollution for Graphify output | QP-A22 | bash -n / smoke / business audit | pass | yes |

## Evidence Required Before Done
- [x] `python3 -m py_compile` for modified Python scripts.
- [x] `bash -n` / `sh -n` for modified shell scripts if touched.
- [x] `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`.
- [x] `starter-pack/project/.agents/scripts/run-workflow-evals.sh`.
- [x] `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`.
- [x] `starter-pack/scripts/verify-workflow-self-check.sh`.
- [x] `git diff --check`.

## Risks
- Over-strict closeout could block pre-commit work; mitigated by separate post-commit validator.
- Docs fact drift could become project-specific; mitigated by explicit table-driven scan paths and no auto semantic inference.
- Active run manifest requirement could expose legacy gaps; mitigated by applying it to declared current Run ID in closeout, not all historical runs.
- Evidence-field-only run manifest extraction could miss a real run path placed in prose; mitigated by requiring actual delivery evidence to live in Verification Matrix / Workflow Trace / Run Evidence / Final Evidence Ledger fields.
- Docs drift path restrictions could miss generated docs under excluded dirs; mitigated by treating runtime/archive/generated layers as non-authoritative for current task facts.
- Closeout evidence-column allowlisting could miss a nonstandard evidence column; mitigated by keeping templates on `evidence` / `artifact` / `manifest` names and adding tests before expanding.
