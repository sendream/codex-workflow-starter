# Findings

## Active Task
- `20260524-policy-auto-reviewer`

## Findings
| finding | evidence | decision |
|---|---|---|
| Existing multi-agent capability existed mostly as isolated reviewer, but was under-used because authorization/start semantics were narrow and not role-specific. | prior fish_asr / kxslyy workflow audits and current docs | promote role-aware assessment |
| Default multi-agent worker systems would conflict with single source of truth, fast path, and deterministic gates. | third-party review and existing workflow goals | reject default worker squad |
| More useful subagent usage needs explicit perspectives: requirements, plan consistency, architecture, QA, security, release, knowledge, docs/API. | workflow details / code review design | accepted |
| Reviewer packet quality and read-only policy must be machine-checkable before handing context to child reviewers. | packet validator behavior evals | accepted |
| Session reviewer authorization must expire with active task/run/repo and permission changes. | authorization model review | accepted |
| `validate-review-authorization.py` was too broad when it scanned normal workflow assessment sections; fish_asr active migration exposed a false positive. | fish_asr sync active migration failure | accepted as workflow validator bug |
| `validate-review-authorization.py` also treated stale historical `## Task` / `## Goal` / `## Requirement Contract` sections and progress summary text as current review/audit intent. | fish_asr task_plan/progress contain old archived task, contract, and summary text | accepted as stale-history false positive |
| Per-start user authorization made multi-agent review easy to skip in high/release tasks. | user feedback and third-party evaluation | add policy-auto internal read-only reviewer authority |

## Decisions
| decision | result | reason |
|---|---|---|
| Add `Multi-Agent Role Assessment` as role-aware isolated review, not a new workflow | accepted | improves reviewer usability without second state source |
| Add `Multi-Agent Planning Challenge` to `task_plan.md` | accepted | allows planning-stage challenge while keeping main Codex plan authoritative |
| Add `Session Reviewer Authorization` to `progress.md` | accepted | reduces repeated not-authorized fallback while keeping scope bounded |
| Enforce reviewer count limits in `validate-reviewer-assessment.py` | accepted | prevents hidden flow tax and default multi-agent spread |
| Require `Reviewer Policy` in review packets | accepted | makes read-only / no-second-state-source boundary checkable |
| Add default implementation worker support | rejected | would create competing writers and more handoff cost |
| Narrow review/audit intent detection to user-intent sections and remove generic `assessment` trigger | accepted | prevents normal implementation gates from requiring Review / Audit Boundary |
| Stop reading generic `## Task` / `## Goal` sections for review/audit authorization trigger | accepted | current active intent should come from `Active Task Snapshot` / contract, not historical baggage |
| Add Policy-Auto Read-Only Reviewer | accepted | high/release/external-system internal reviewers can start without repeated authorization while write/external boundaries remain explicit |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `workflow-details.md` External / Isolated Agent Review | promote | updated | multi-agent assessment design | high | reviewer policy changes | keep role-aware rules canonical |
| `code_review.md` Isolated Reviewer | promote | updated | role-aware review design | high | review trigger changes | keep review semantics aligned |
| `task_plan.md` template | promote | updated | planning challenge need | high | planning template changes | record role challenge without second plan |
| `progress.md` template | promote | updated | authorization/disposition need | high | reviewer auth changes | record session auth and role disposition |
| `validate-reviewer-assessment.py` | promote | updated | deterministic gap | high | reviewer assessment changes | enforce trigger/count/disposition semantics |
| `validate-role-review-packet.py` | promote | updated | packet safety gap | high | packet policy changes | enforce read-only packet policy |
| `case-47-multi-agent-role-assessment.md` | promote | added | eval coverage gap | high | role assessment changes | prevent regression |
| `validate-review-authorization.py` | promote | updated | fish_asr false positive | high | review authorization trigger changes | keep review-only guard from blocking normal implementation tasks |
| `validate-reviewer-assessment.py` | promote | updated | policy-auto reviewer authorization | high | reviewer start authority changes | enforce policy-auto, external opt-in, and reviewer-count limits |

## Reboot Facts
- 当前 active task：`20260524-policy-auto-reviewer`。
- 当前阶段：completed。
- 当前授权：只允许修改 /home/lsy/code/codex-workflow starter-pack/workflow 文件；不允许改业务项目、部署、commit 或 push。
- 已验证：Python syntax、Python behavior evals、base smoke、workflow evals、full profile apply+smoke、active task migration、`git diff --check` 均通过；policy-auto regression 证据见 `.agent-state/runs/20260524-policy-auto-reviewer/outputs/`。
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
