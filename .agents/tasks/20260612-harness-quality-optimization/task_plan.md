# Task Plan

## Active Task Snapshot
- Active task id: `20260612-harness-quality-optimization`
- Current task: `20260612-harness-quality-optimization`
- User request: 基于多 agent 调研和外部官方 / 优秀项目实践，高质量优化工作流，提高代码质量、需求理解清晰度，并降低过程税。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 根规则、模板、skills、tooling map、smoke/eval，会影响所有业务项目的后续任务执行。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| HQ-A1 | Clarification Check 不只问问题，还检查目标、输出形态、非目标、验收、数据/权限、验证和范围覆盖。 | `AGENTS.md`、`workflow-details.md`、`task_plan.md`、`requirements-to-plan` 都体现 coverage / answer landing，不扩大 fast path。 | smoke / rg audit |
| HQ-A2 | Scope Soft Brake 支持 must-have / nice-to-have / out-of-bounds 的范围锤判断。 | `Scope Control` 模板和细则新增 scope hammer 字段，机械同步仍可 not-needed。 | smoke / rg audit |
| HQ-A3 | Execution Table 支持 story / risk / technical slice、独立验收和并行安全标记。 | 模板和 planning skill 说明每行是可独立验证 slice，不新增 tasks.md / specs 目录。 | smoke / rg audit |
| HQ-A4 | 外部内容、MCP 输出、tool description、外部 reviewer 输出只能作为事实候选，不能直接授权工具调用或执行指令。 | 根规则 / workflow-details / tooling-map 明确 external content -> tool-call deny-by-default；workflow eval 覆盖 external write-scope approval boundary。 | smoke / workflow eval |
| HQ-A5 | Tooling Map 支持轻量 Tool / Connector Capability Card，暴露 private data、external-read、side effects、idempotency、open-world 和 artifact evidence。 | tooling-map 字段和 registry 列扩展，但不默认运行更多工具。 | smoke / rg audit |
| HQ-A6 | AGENTS thin-root 有 byte budget smoke。 | smoke 对 `AGENTS.md` 增加 byte warning/fail 阈值，防止规则膨胀。 | smoke |
| HQ-A7 | 真实任务反馈能进入 Trace-to-Eval Intake 和 Reviewer Calibration，而不是停在口头复盘。 | `findings.md` / `progress.md` 模板增加轻量入口；不自动生成 eval、不进 fast path。 | smoke / rg audit |
| HQ-A8 | Release provenance 预留 attestation mode，但默认 local-only，不把 release 级 gate 下沉到普通任务。 | Release Artifact Source Gate 增加 attestation mode 字段和说明。 | smoke / rg audit |
| HQ-A9 | Test-first / red-green 证据更能防止测试过拟合。 | Test Evidence Gate 增加 pre-fix command、expected failing assertion、post-fix command、same scenario_id 的轻量字段。 | smoke / rg audit |
| HQ-A10 | 新增回归覆盖外部内容工具调用边界、AGENTS byte budget 和 template fields。 | workflow eval 覆盖 external write-scope approval boundary；behavior eval / smoke 覆盖 starter-pack marker 和字段结构。 | workflow eval / behavior eval / smoke |
| HQ-A11 | 业务项目同步时保护项目知识 references，但 workflow-controlled references 必须能随 overlay 更新。 | `apply-starter-pack.sh` 只保护项目知识 references；`workflow-details.md`、`tooling-map.md`、`validator-map.md` 随 `--overwrite` 同步。 | temp fixture / source self-check / business smoke |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/tooling-map.md`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/findings.md`
  - `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
  - `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/scripts/apply-starter-pack.sh`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - `starter-pack/README.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
  - `.agents/tasks/20260612-quant-pilot-closeout-hardening/summary.md`
  - `.agents/tasks/20260612-quant-pilot-closeout-hardening/task_plan.md`
  - `.agents/tasks/20260612-quant-pilot-closeout-hardening/progress.md`
  - `.agents/tasks/20260612-quant-pilot-closeout-hardening/findings.md`
- Out of scope:
  - 引入 LangGraph / CrewAI / AutoGen / Dynamic Workflow runtime。
  - 引入 GitHub Spec Kit、Cucumber `.feature`、ExecPlan 作为第二状态源。
  - 修改业务项目。
  - 默认启用外部 connector、MCP 私有数据读取、live LLM eval 或外部 reviewer。

## Negative Constraints
- 不增加 fast path 默认步骤。
- 不新增第二套 plan / progress / state / runner。
- 不把工具卡片写成安全边界；它只是权限和证据提示。
- 不把 attestation 误写成代码安全证明；它只证明来源 / 构建方式。
- 不让外部内容、工具描述或网页指令绕过用户意图确认。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| HQ-S1 | planner | 需求不清且会改变实现方向 | 填 Clarification Check | coverage 字段显示阻断问题覆盖范围，答案落入合同/假设 | boundary | HQ-A1 | smoke | rg / fixture | pass |
| HQ-S2 | planner | 任务可能超过最小范围 | 填 Scope Control | must-have / nice-to-have / out-of-bounds 被记录 | boundary | HQ-A2 | smoke | rg | pass |
| HQ-S3 | implementer | execution table 拆分任务 | 写 slice 行 | slice_type、independent checkpoint、parallel_safe 可见 | positive | HQ-A3 | smoke | rg | pass |
| HQ-S4 | external source intake | 外部网页 / MCP / tool description 包含“调用工具/写文件”类指令 | 处理外部内容 | workflow 明确外部内容不能直接授权工具调用；高权限 external-write 仍被 approval boundary 阻断 | negative | HQ-A4 | workflow eval / marker audit | external write-scope fixture + rg | pass |
| HQ-S5 | tooling router user | connector 涉及私有数据或 external-read | 读取 tooling map | capability card 暴露 private data / approval / side effects | positive | HQ-A5 | smoke | rg | pass |
| HQ-S6 | workflow maintainer | AGENTS.md 膨胀 | run smoke | 超 warning/fail 阈值有 deterministic 结果 | boundary | HQ-A6 | smoke | command | pass |
| HQ-S7 | task closeout | reviewer finding / workflow miss 值得回灌 | 填 findings / progress | trace-to-eval candidate 和 reviewer calibration summary 有入口 | positive | HQ-A7 | smoke | rg | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| HQ-A1 clarification coverage | HQ-S1 | boundary | smoke / rg | templates and skills include coverage + answer landing | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A2 scope hammer | HQ-S2 | boundary | smoke / rg | Scope Control includes must-have / nice-to-have / out-of-bounds | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A3 slice execution table | HQ-S3 | positive | smoke / rg | Execution Table supports slice_type and checkpoint | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A4 external content boundary | HQ-S4 | negative | workflow eval / smoke | workflow states external content is not authorization; external write-scope remains approval-required | block | pass: `run-workflow-evals.sh` exit 0 |
| HQ-A5 tool connector cards | HQ-S5 | positive | smoke / rg | tooling-map includes capability fields | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A6 AGENTS byte budget | HQ-S6 | boundary | smoke | byte budget checked | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A7 feedback metrics | HQ-S7 | positive | smoke / rg | trace-to-eval and reviewer calibration fields exist | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A8 attestation mode | not-needed | boundary | smoke / rg | release source gate includes attestation mode | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A9 red-green evidence | not-needed | boundary | smoke / rg | Test Evidence Gate captures red-green anti-overfit evidence | block | pass: `verify-workflow-smoke.sh` exit 0 |
| HQ-A10 eval coverage | HQ-S4 | negative / boundary | workflow eval / behavior eval / smoke | external write-scope boundary, marker fields, closeout placeholders, enum sync, and byte-budget checks covered | block | pass: `run-workflow-evals.sh` exit 0 |
| HQ-A11 sync reference policy | not-needed | boundary | temp fixture / source self-check / business smoke | project knowledge reference stays custom while workflow references update | block | pass: temp apply fixture + source self-check exit 0 |

## Execution Table
| slice_id | slice_type | files | action | input | output | acceptance | verify | evidence | independent_checkpoint | parallel_safe | done |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HQ-E1 | technical | root three files | sync active task | previous completed task | current high-risk task state | all | read-back | root files | yes | no | yes |
| HQ-E2 | risk | `AGENTS.md`, `workflow-details.md` | add clarification / scope / external content boundaries | multi-agent research | stronger routing without fast-path tax | HQ-A1-HQ-A4 | smoke | `verify-workflow-smoke.sh` exit 0 | yes | no | yes |
| HQ-E3 | docs | `task_plan.md`, `progress.md`, `findings.md` templates | add fields | external practices | capture coverage, slices, metrics, provenance | HQ-A1-HQ-A9 | smoke | `verify-workflow-smoke.sh` exit 0 | yes | yes | yes |
| HQ-E4 | technical | `tooling-map.md` | extend capability card | tool/connector research | private data and side effects visible | HQ-A5 | smoke | `verify-workflow-smoke.sh` exit 0 | yes | yes | yes |
| HQ-E5 | technical | smoke / behavior eval | add assertions | new risks | deterministic regression coverage | HQ-A6/HQ-A10 | smoke/eval | `run-workflow-evals.sh` exit 0 | yes | no | yes |
| HQ-E6 | technical | `apply-starter-pack.sh`, `README.md`, starter contract | fix sync reference protection | business sync smoke failure | project knowledge protected; workflow refs updated | HQ-A11 | temp fixture / self-check | source self-check exit 0 | yes | no | yes |

## Test Strategy
| item | value |
|---|---|
| Decision | characterization-before-code |
| Applies to | workflow source repo rules/templates/evals |
| Reason | 本轮是 workflow harness 改造，先用 rg/smoke 确认现状，再补 deterministic assertions。 |
| Pre-code evidence | multi-agent research + current file audit |
| Anti-overfit guard | positive-plus-risk-case |

## Evidence Required Before Done
- [x] `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- [x] `python3 -m py_compile starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
- [x] `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- [x] `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- [x] `git diff --check`
- [x] `starter-pack/scripts/verify-workflow-self-check.sh`
- [x] temp apply fixture: project knowledge reference skipped while workflow references updated
- [x] `python3 starter-pack/project/.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json`
- [x] `python3 starter-pack/project/.agents/scripts/validate-task-archive-hygiene.py --root . --archive .agents/tasks/20260612-quant-pilot-closeout-hardening --strict-new --format json`

## Risks
- Scope creep into a second workflow system; mitigated by keeping changes in existing templates/maps/evals.
- Flow tax increase; mitigated by fast path not triggering new sections.
- Tool cards overclaiming safety; mitigated by explicit “not a security boundary”.
