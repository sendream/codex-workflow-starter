# Findings

## Active Task
- Active task id: `20260607-dynamic-agent-campaign-p1`

## Findings
| finding | evidence | decision |
|---|---|---|
| Dynamic Agent Campaign needs machine boundaries before real rollout. | The design document intentionally rejects a default runner, but without a structural validator campaign files could become a mini workflow state. | Add `validate-dynamic-agent-campaign.py` before encouraging campaign artifacts. |
| Single reviewer campaign is negative value by default. | Existing role-review packet + Role Review Summary already handles one reviewer with less flow tax. | Validator rejects single-reviewer campaign unless metrics collection, explicit experiment, or broad audit applies. |
| `external-system` should not be treated as an external model reviewer. | Initial behavior eval failed because the validator scanned the whole manifest and matched `external-system`. | Restrict external reviewer detection to selected reviewer roles/tool/profile fields. |
| External reviewer opt-in alone is insufficient. | Third-party model use may transmit code/diff/evidence outside local runtime. | Campaign validator requires standing/explicit opt-in and sanitizer-pass artifact before external reviewer use. |
| Cheap reviewer profiles must not final-pass high-risk release/security review. | Future role model optimization is cost-driven and could weaken high-risk review quality. | Validator rejects `cheap-explorer` final pass for high/release release/security review. |
| Campaign metrics are needed before model/profile optimization. | Without accepted/rejected/false-positive/incomplete/cost fields, dynamic agent value cannot be measured. | Metrics template and validator require core quality/cost fields. |

## Decisions
| decision | result | reason |
|---|---|---|
| Add default dynamic runner | rejected | would duplicate routing and create permission/state ambiguity |
| Add campaign templates | accepted | low-cost artifact scaffolding with hard non-state-source wording |
| Add campaign structural validator | accepted | necessary before any campaign rollout or business-project trial |
| Add live LLM eval / reviewer execution | rejected for this task | current objective is deterministic structure and static fixtures |
| Add case-49 and behavior fixtures | accepted | prevents future drift in campaign boundaries |
| Treat campaign as required for high/release | rejected | high/release already have reviewer assessment; campaign only for 2+ reviewers / metrics / experiment / broad audit |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `validate-dynamic-agent-campaign.py` | promote | updated | dynamic-agent campaign P1 implementation | high | campaign manifest schema changes | provides structural guard before campaign rollout |
| `multi-agent-campaign.md` / `campaign-manifest.json` | promote | updated | dynamic-agent campaign P1 implementation | high | campaign artifact format changes | gives future reviewers a bounded artifact shape |
| `case-49-dynamic-agent-campaign.md` | promote | updated | behavior eval implementation | high | campaign validator rules change | captures positive/negative campaign expectations |
| `case-dynamic-agent-campaign.json` | promote | updated | trajectory fixture implementation | medium | trajectory fixture schema changes | records static expected/forbidden campaign events |
| role model profiles | defer | backlog | dynamic agent plan | medium | after real campaign metrics exist | should not be implemented before quality/cost data exists |

## Reboot Facts
- 当前 active task：`20260607-dynamic-agent-campaign-p1`。
- 当前阶段：completed / validated.
- 当前授权：允许修改 `/home/lsy/code/codex-workflow` 的 starter-pack campaign templates/scripts/evals/docs 和根三文件；不允许修改业务项目、Codex Home、部署、live reviewer 或引入 runner。
- 已验证：py_compile、shell syntax、base smoke、workflow eval、behavior eval、traceability、evidence-waiver、reviewer-assessment、knowledge-promotion 均通过。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
