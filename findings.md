# Findings

## Active Task
- `20260530-reviewer-start-authority-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Current workflow already contains the valuable multi-agent controls. | Policy-Auto, Agent Brief, Reviewer Policy, Role Review Summary, packet validator, reviewer assessment validator, and validator-map already exist. | do not add a new multi-agent runtime |
| Reviewer startup needed stronger linkage to packet validation. | assessment previously checked packet path but not packet validator status / command / artifact. | add packet validator evidence fields and checks |
| External model reviewers needed a sharper boundary. | policy-auto is intended for internal Codex read-only reviewers; external model reviewers require standing opt-in / explicit authorization. | reject external reviewer under plain policy-auto |
| Strict review packets should not carry raw large logs. | large packet files were warning-only; high/release external review can leak tokens or sensitive text. | fail strict high/release packets with large raw files |
| Standard flow-tax was still a risk. | Behavior Contract wording could pull ordinary standard behavior changes into scenario tables; ship-check core could look release-like. | narrow trigger and lighten standard ship-check wording |

## Decisions
| decision | result | reason |
|---|---|---|
| Add reviewer execution registry as a new file | deferred | existing progress tables plus validator evidence rows are enough for now; avoid second state source |
| Add canonical `role-review-result.json` support | accepted | optional machine-readable result validation improves mergeability without becoming required pre-review |
| Make external reviewers use `external-standing-opt-in` / explicit authorization | accepted | prevents internal Policy-Auto from sending code to external services by default |
| Require packet validator evidence for started / invalid packet paths | accepted | closes the gap between assessment and packet validator |
| Reduce ordinary standard behavior-contract pressure | accepted | preserves low flow tax while retaining contract checks for real ambiguity / cross-layer risk |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `AGENTS.md` | promote | updated | reviewer policy / behavior trigger | high | reviewer or behavior contract routing changes | keep root routing accurate but thin |
| `workflow-details.md` | promote | updated | Policy-Auto / external boundary / behavior trigger | high | reviewer details change | canonical reviewer details live here |
| `progress.md` template | promote | updated | reviewer status / packet validator evidence | high | assessment template changes | keep handoff and validator inputs aligned |
| `task_plan.md` template | promote | updated | behavior trigger narrowing | high | planning trigger changes | reduce standard task flow tax |
| `role-review-packet.md` template | promote | updated | result JSON guidance | high | reviewer packet schema changes | preserve auditable reviewer output |
| `validate-reviewer-assessment.py` | promote | updated | authority and packet evidence checks | high | reviewer assessment semantics change | deterministic enforcement |
| `validate-role-review-packet.py` | promote | updated | large packet / result JSON checks | high | packet validation changes | deterministic packet safety |
| `run_behavior_evals.py` | promote | updated | new positive/negative fixtures | high | validator behavior changes | regression protection |
| `ship-check` | promote | updated | standard flow-tax reduction | high | delivery check changes | avoid release-lite standard tasks |

## Reboot Facts
- 当前 active task：`20260530-reviewer-start-authority-hardening`。
- 当前阶段：completed.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 三文件；不允许改业务项目、Codex Home、部署、commit 或 push。
- 当前范围：reviewer validators, templates, AGENTS/workflow-details/code_review/README, planning/requirements/ship-check skills, behavior evals, smoke, root three files.
- 禁止项：不新增 runtime，不默认多 agent 编队，不让子 agent 写文件，不让外部模型默认 policy-auto，不加第二状态源。
- 下一步验证：not-needed unless more edits are requested; python syntax, behavior eval, base smoke, workflow evals, and full profile smoke passed.
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
