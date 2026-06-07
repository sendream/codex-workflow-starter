# Findings

## Active Task
- Active task id: `20260607-dynamic-agent-campaign-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Sanitizer and packet validator fields can become paper compliance if artifacts are not checked. | Multi-agent audit identified that `validate-dynamic-agent-campaign.py` accepted non-placeholder sanitizer / packet validator strings too easily. | Require artifact path under `.agent-state/runs/...` and pass-like status / exit code. |
| Campaign role closure needs stronger alignment than “field exists”. | Audit found selected roles, role review result, and disposition summary could drift. | Require `selected_roles` to match `role_reviews`, require result file, and require valid main disposition per role. |
| Campaign disposition summary must not become another tracker. | A follow-up / owner / task status column would turn campaign into state. | Reject tracker-like disposition summary text and require `progress.md#Role Review Summary` reference. |
| Token budget `unavailable` weakens dynamic-agent cost control. | Audit noted unavailable budget is not a real budget. | Reject `unavailable`; allow low/medium/high/exact or numeric budget. |
| Role review result JSON should follow the same Output Contract as the prompt. | Audit found packet validator mostly checked evidence levels, not required finding fields. | Validate role matches Agent Brief and finding rows include linked ids, claim, evidence, and recommended disposition. |
| Static trajectory fixtures need to be consumed by a deterministic check. | Audit noted trajectory fixtures existed but were not schema-consumed. | Add behavior runner schema check for `.agents/evals/trajectory/*.json` and dynamic campaign required events. |
| Full profile smoke still had pre-Policy-Auto reviewer wording. | Business-project full sync exposed `code review guide requires explicit approval for subagent review`. | Replace the full profile assertion with Policy-Auto / start authority wording and verify full profile install smoke. |

## Decisions
| decision | result | reason |
|---|---|---|
| Add default dynamic runner | rejected | still duplicates routing and risks second state source |
| Add stricter campaign artifact checks | accepted | low-cost deterministic guard for external reviewer and packet validation safety |
| Add role-result and state-source semantic checks | accepted | prevents reviewer packet / result drift and second-state-source ambiguity |
| Add trajectory fixture schema consumption | accepted | ensures trajectory fixtures are regression inputs, not documentation only |
| Keep explicit user approval as the internal reviewer start rule | rejected | internal read-only reviewers now use Policy-Auto start authority under high/release/external-system constraints |
| Start another live reviewer for this fix | rejected for this task | the work directly implements the prior multi-agent review findings; deterministic checks cover the changed behavior |
| Modify business projects during implementation | rejected for implementation phase | later deployment to known business projects is authorized by the user’s explicit `提交推送并部署到所有已知业务项目` request |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `validate-dynamic-agent-campaign.py` | promote | updated | multi-agent audit remediation | high | campaign manifest schema changes | structural validator now enforces artifact-backed campaign closure |
| `validate-role-review-packet.py` | promote | updated | multi-agent audit remediation | high | role packet Output Contract changes | packet validator now checks result contract and state-source semantics |
| `run_behavior_evals.py` | promote | updated | behavior regression hardening | high | trajectory fixture schema changes | static trajectory fixtures are now consumed by deterministic eval |
| `case-49-dynamic-agent-campaign.md` | promote | updated | multi-agent audit remediation | high | campaign validator rules change | case now reflects sanitizer/pass artifacts, selected role alignment, and tracker guard |
| role model profiles | defer | backlog | dynamic agent plan | medium | after real campaign metrics exist | still not implemented before quality/cost data exists |

## Reboot Facts
- 当前 active task：`20260607-dynamic-agent-campaign-hardening`。
- 当前阶段：completed / validated.
- 当前授权：允许修改 `/home/lsy/code/codex-workflow` 的 starter-pack campaign validators/evals/templates/docs 和根三文件；不允许修改业务项目、Codex Home、部署、live reviewer 或引入 runner。
- 已验证：py_compile、shell syntax、base smoke、full profile smoke、workflow eval、behavior eval、root strict validators、`git diff --check` 均通过。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
