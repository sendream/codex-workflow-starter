# Task Plan

## Active Task Snapshot
- Active task id: `20260609-quant-feedback-loop-hardening`
- Current task: `20260609-quant-feedback-loop-hardening`
- User request: 从 `~/quant` 项目验证 archive / run manifest / feedback loop 结论是否真实存在、是否起作用，并把泛化缺口落实到 workflow 源仓库。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack validators、templates、eval fixtures 和 smoke，影响所有业务项目的 workflow 行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| QF-A1 | run manifest validator 不应把脱敏 secret/sensitive/dependency scan 报告误判成 raw secret。 | 明确 scan report 例外边界；仍阻断 `.env`、pem、token、dump、HAR、raw secret 文件。 | behavior eval / py_compile |
| QF-A2 | new archive strict schema 与模板、validator、eval 一致。 | 新 archive 必须有 summary-first 字段、合法 status/risk_tier/knowledge_promotion、acceptance_or_scenario_ids；legacy 仍可 warn。 | behavior eval |
| QF-A3 | history search 的调用方式和可执行性稳定。 | 主推位置参数 CLI；脚本可直接执行；文档不再使用过期 `--query`。 | smoke / behavior eval |
| QF-A4 | Real Task Feedback Loop 只做候选信号，不变成 backlog / 第二状态源 / 自动 eval 生成器。 | 模板、workflow-details、validator 和 eval 都限制候选枚举、证据和 anti-tracker 词。 | behavior eval / smoke |
| QF-A5 | 根三文件只保留当前 active task；上一任务完整归档。 | `.agents/tasks/20260609-source-workflow-self-check/` 包含 summary 和三文件；根三文件 active id 一致。 | archive validator |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-run-manifest.py`
  - `starter-pack/project/.agents/scripts/validate-task-archive-hygiene.py`
  - `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/templates/findings.md`
  - `starter-pack/project/.agents/templates/task_archive.md`
  - root three files and `.agents/tasks/20260609-source-workflow-self-check/`
- Out of scope:
  - Modifying quant or any business project.
  - Adding a dynamic workflow runner, memory runtime, new state source, or live LLM eval.
  - Auto-generating evals, references, skills, issues, or backlog items from feedback.
  - Commit / push unless later requested.

## Negative Constraints
- Do not weaken sensitive artifact blocking to pass raw secret paths.
- Do not make legacy archives block unrelated active work.
- Do not add `--query` as a second history-search API.
- Do not let Real Task Feedback become a tracker with owner, due date, status flow, next action, or auto-generation semantics.
- Do not write business-project facts into starter templates.

## Multi-Agent Planning Challenge
| role | trigger | packet / evidence | verdict | main disposition |
|---|---|---|---|---|
| run-manifest / evidence reviewer | quant false positive on scan report artifacts | subagent James | accepted | Fix manifest validator narrowly; keep raw secret blocks. |
| archive / history reviewer | archive schema and history search usability | subagent Jason | accepted | Enforce strict new archive schema, keep legacy-warn, fix CLI doc/eval. |
| feedback-loop reviewer | real task feedback risks | subagent Ramanujan | accepted | Add candidate-only feedback section and validate via existing knowledge validator. |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| QF-S1 | maintainer | current run manifest references run-local `secret-scan-*.stdout.log` | validate run manifest strict current | validator passes as explicit scan report artifact | positive | report must stay under run dir | QF-A1 | behavior eval | Python runner | pass |
| QF-S2 | maintainer | current run manifest references `secrets.txt` / token / pem / `.env` | validate run manifest strict current | validator fails with sensitive/raw path | negative | scan-report exception cannot override raw secret files | QF-A1 | behavior eval | Python runner | pass |
| QF-S3 | maintainer | new archive lacks acceptance ids or uses invalid status / KP enum | validate archive strict-new | validator fails | negative | legacy-warn remains non-blocking | QF-A2 | behavior eval | Python runner | pass |
| QF-S4 | maintainer | history search is copied into a new project | execute `search-workflow-history.py <term> --root .` | direct executable script works and searches summaries/manifests only | positive | no `--query` dual API | QF-A3 | smoke / eval | shell + Python runner | pass |
| QF-S5 | maintainer | findings include real-task feedback candidate | validate knowledge promotion | candidate with evidence passes; tracker/auto-generation language fails | positive/negative | no backlog / auto eval | QF-A4 | behavior eval | Python runner | pass |
| QF-S6 | maintainer | previous source self-check task completed | archive task and reset root three files | root active id is current; previous task is summary-first archive | regression | archive is reference-only | QF-A5 | validator | archive hygiene | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| QF-A1 run manifest scan boundary | QF-S1, QF-S2 | positive/negative | behavior eval | scan report pass; raw secret fail | block | pass |
| QF-A2 archive schema | QF-S3 | negative | behavior eval | invalid status, missing acceptance ids, invalid KP fail | block | pass |
| QF-A3 history search CLI | QF-S4 | positive | smoke / behavior eval | executable bit and positional query pass | block | pass |
| QF-A4 feedback loop candidate-only | QF-S5 | positive/negative | behavior eval / smoke | candidate with evidence pass; tracker/autogen fail | block | pass |
| QF-A5 active task archive handoff | QF-S6 | regression | archive validator | previous archive summary-first; root active task current | block | pass |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `validate-run-manifest.py` | narrow scan report exception | quant false positive | safe scan-report type/name exception + never-safe raw path block | QF-A1 | behavior eval | pass | yes |
| `validate-task-archive-hygiene.py` / `task_archive.md` | strict archive schema alignment | archive gaps | required acceptance ids and enum checks | QF-A2 | behavior eval | pass | yes |
| `search-workflow-history.py` / case docs | stabilize CLI | chmod + docs mismatch | executable script with positional query | QF-A3 | smoke/eval | pass | yes |
| `findings.md` / `validate-knowledge-promotion.py` / workflow details | add Real Task Feedback Loop | true-task feedback gap | candidate-only feedback validation | QF-A4 | behavior eval | pass | yes |
| root three files / `.agents/tasks/...` | archive previous task and set current active task | completed self-check task | summary-first archive + active id reset | QF-A5 | archive validator | pass | yes |

## Evidence required before done
- [x] `python3 -m py_compile` for modified Python scripts.
- [x] `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`.
- [x] `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` from `starter-pack/project`.
- [x] `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`.
- [x] `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` from `starter-pack/project`.
- [x] `python3 starter-pack/project/.agents/scripts/validate-task-archive-hygiene.py --root . --archive .agents/tasks/20260609-source-workflow-self-check --strict-new --format json`.
- [x] `git diff --check`.

## Risks
- Scan-report exception could mask raw secret paths if too broad; mitigated by never-safe patterns and negative evals.
- Strict archive schema could create legacy noise; mitigated by `--legacy-warn` boundary.
- Feedback loop could become a backlog; mitigated by validator anti-tracker checks and candidate-only language.
