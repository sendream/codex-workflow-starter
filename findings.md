# Findings

## Active Task
- `20260524-hermes-inspired-workflow-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Hermes has useful loop guardrail mechanics but its runtime would create a second state/tool system. | subagent and Gemini review; local Hermes source inspection | adopt failure signatures, reject runtime |
| Existing Failure Loop Guard is mostly natural-language; repeated failures need a structured signature. | `workflow-details.md` and `progress.md` inspection | add `Execution Loop Health` + validator |
| Existing evidence rules already discourage long logs, but need explicit thresholds and manifest language. | Run Evidence / Release Source rules | add `Large Output Policy` |
| Sensitive guard had warning/strict modes but no non-overridable hardline layer. | `sensitive-command-guard.py` inspection | add hardline block patterns |
| Skill promotion is already assessment-gated; Hermes curator should only inspire report-only diagnostics. | Local Skill Promotion rules | add `skill-curator-report.py`, no mutation |
| History search can reduce repeated context loading if limited to summaries/manifests. | `.agent-state` and `.agents/tasks` rules | add read-only `search-workflow-history.py` |
| Existing evals check many validators but should explicitly catch agent over-claim. | behavior runner inspection | add PASS/WAIVED over-claim fixtures |

## Decisions
| decision | result | reason |
|---|---|---|
| Adopt Hermes-inspired loop health | accepted | reduces repeated blind retries without adding runtime |
| Mark compact/handoff summaries reference-only | accepted | prevents old context from becoming active instructions |
| Artifactize large outputs | accepted | lowers token waste and preserves auditability |
| Add hardline sensitive block | accepted | blocks non-recoverable destructive commands even without strict flag |
| Add skill curator report | accepted | useful diagnostics without automatic skill mutation |
| Add workflow history search | accepted | explicit summary/manifest search avoids raw log scanning |
| Install or integrate Hermes runtime | rejected | conflicts with starter-pack boundary and single state source |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `workflow-details.md` loop/output/compaction rules | promote | updated | Hermes review + local workflow gaps | high | loop/output policies change | keep core rules canonical |
| `progress.md` Execution Loop Health | promote | updated | repeated failure drift | high | progress template changes | make retry behavior auditable |
| `sensitive-command-guard.py` hardline block | promote | updated | Hermes security review | high | sensitive guard policy changes | non-overridable destructive command floor |
| `run_behavior_evals.py` over-claim fixtures | promote | updated | eval gap | high | evidence/waiver validator changes | prevent evidence-free completion claims |

## Local Skill Candidate Log
| Item | Type | Source | Trigger | Evidence | Decision |
|---|---|---|---|---|---|
| workflow skill curation diagnostics | skill-update-candidate | Hermes curator comparison | repeated skill governance discussions | `skill-curator-report.py` | candidate |

## Reboot Facts
- 当前 active task：`20260524-hermes-inspired-workflow-hardening`。
- 当前阶段：closed。
- 已完成计划：新增 loop health validator、hardline sensitive guard、read-only skill/history scripts、progress template section、workflow-details policy、behavior eval fixtures，并完成 syntax/smoke/eval/full-profile/contract validation。
- 剩余：如用户要求，提交、推送或同步到业务项目；否则无阻断项。
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
