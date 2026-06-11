# Findings

## Active Task
- Active task id: `20260611-task-closeout-gate-hardening`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| TC-F1 | high / release / external-system 任务虽然有多个 validators，但缺一个 fail-closed closeout 总入口，agent 仍可能选择性漏跑。 | S1 | accepted | 新增 `validate-task-closeout.py`，只编排现有 validators。 |
| TC-F2 | 被 Final Evidence Ledger 或 Workflow Trace 引用的 run manifest 如果不被统一检查，manifest-first 可能停留在文档层。 | S1 | accepted | closeout 自动提取 `.agent-state/runs/<run_id>/manifest.json` 并 strict 校验。 |
| TC-F3 | 任务完成后的 archive hygiene 需要显式入口，但不应默认全量扫历史阻断当前任务。 | S2 | accepted | closeout 仅在 `--archive` / `--require-archive` 下检查 archive。 |
| TC-F4 | 真实 workflow 缺陷需要从 findings 进入 eval candidate，但不能变成自动生成队列或 tracker。 | S2 | already-covered | 现有 `Real Task Feedback Loop` 与 validator 已覆盖，本轮只借 closeout eval 使用。 |
| TC-F5 | 新 closeout 入口如果只写文档不进 smoke/eval，很容易漂移。 | S1 | accepted | smoke、case-52、behavior eval、validator-map、workflow-details 同步更新。 |
| TC-F6 | closeout 只校验显式 `manifest.json` 会让 artifact-only run evidence 绕过 manifest-first。 | S1 | accepted-fixed | `validate-task-closeout.py` now extracts every `.agent-state/runs/<run_id>/...` reference and validates the run manifest; behavior eval includes an artifact-only missing-manifest negative fixture. |
| TC-F7 | 裸 `artifact` 会误触发 Release Artifact Source Gate，给普通 evidence artifact 增加发布级流程税。 | S2 | accepted-fixed | closeout artifact signal now matches release-source semantics and behavior eval asserts ordinary evidence artifacts are not release artifacts. |
| TC-F8 | `sha256: not-needed` 在 strict run manifest fixture 中削弱 manifest-first 可信度。 | S2 | accepted-fixed | `validate-run-manifest.py --strict-current` now requires a 64-hex digest or non-empty digest map; fixtures use 64-hex values. |
| TC-F9 | `task_closeout=waived` 容易成为第二 waiver 状态源。 | S3 | accepted-fixed | progress template now supports only `not-needed / focused / strict-pass / strict-fail`; waiver authority remains in owning gate rows. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| TC-D1 | 新增 `validate-task-closeout.py`，不扩展 `validate-active-task-migration.py`。 | 后者语义是 workflow 升级后的迁移检查；closeout 是交付收口总闸，职责不同。 |
| TC-D2 | closeout 只编排现有 validators，不创建 runner、不启动 reviewer。 | 保持单主线、低流程税和无第二状态源。 |
| TC-D3 | archive hygiene 只在显式 archive 参数下作为 closeout 的一部分。 | 避免旧历史包袱阻断当前 active task。 |
| TC-D4 | `task_closeout` 只作为 Workflow Trace 高层事件。 | 它记录是否跑了总闸，不替代 Final Evidence Ledger 或 validator artifacts。 |
| TC-D5 | 根三文件不引用本地 `.agent-state` reviewer packet 作为 tracked evidence。 | 本轮 multi-agent review 是用户触发的 bounded audit；durable evidence summary 放入 `docs/evidence/`，避免根三文件依赖未跟踪运行态。 |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `.agents/references/validator-map.md` | promote | updates | updated | multi-agent research and implementation | high | when closeout validators or gate routing changes | Added closeout bundle entry. |
| `.agents/references/workflow-details.md` | promote | updates | updated | multi-agent research and implementation | high | when evidence / closeout rules change | Added Task Closeout Gate section. |
| `.agents/skills/ship-check/SKILL.md` | promote | updates | updated | closeout gate implementation | high | when high-risk addendum changes | Ship-check now routes high-risk closeout through closeout validator. |
| `.agents/evals/case-52-task-closeout-gate.md` | promote | new | updated | behavior eval gap | high | when closeout gate changes | New regression case for closeout bundle. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| workflow miss | eval-candidate | behavior eval | multi-agent research finding TC-F1 | `starter-pack/project/.agents/evals/case-52-task-closeout-gate.md` | implemented as static deterministic fixture, not tracker |

## Reboot Facts
- Current active task is `20260611-task-closeout-gate-hardening`.
- Scope is starter-pack base workflow source and root three files only.
- No business projects are modified in this task.
- Next step: run smoke/eval/root validators, then multi-agent review.
