# Findings

## Active Task
- Active task id: `20260613-context-reference-flow-tax-campaign-hardening`

## Context
- Source: user requested multi-agent deep research of the workflow before high-quality fixes.
- Decision: fix durable harness gaps surfaced by subagents: context/reference safety, full-profile flow-tax, template scaling, dynamic campaign metrics, and active-task archive discipline.
- Boundary: do not introduce runtime/memory systems, do not modify business projects, and do not turn new checks into default fast path gates.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| CF-F1 | flow-tax / fast path | Full profile planning hook could treat raw `task_plan.md` templates or review-only records as active coding context. | S1 | accepted | Hook now requires active metadata and bypasses review-only/plan-only records; full smoke covers it. |
| CF-F2 | context security | Default context/reference Markdown had no prompt-injection-like scan for unnegated “ignore instructions”, secret exfiltration, or approval bypass text. | S1 | accepted | Added curated `validate-context-references.py` with strict mode and behavior fixtures. |
| CF-F3 | archive / freshness | Long-term references lacked a report-only freshness check; archive/search work existed but did not cover reference metadata hygiene. | S2 | accepted | Context validator also checks required reference metadata and optional max age. |
| CF-F4 | campaign ROI metrics | Campaign metrics could exist without matching role results; ROI fields were missing. | S2 | accepted | Added `campaign-metrics.json` and consistency checks in campaign validator. |
| CF-F5 | template flow tax | Full templates did not explicitly budget which sections compact/normal tasks may omit. | S2 | accepted | Added scale budget sections to task/progress templates. |
| CF-F6 | regression coverage | New safety/flow-tax rules needed deterministic eval/smoke registration. | S1 | accepted | Added case-53 and expanded behavior/base/full/workflow smoke coverage. |
| CF-F7 | root task state | Previous completed root task had to be archived before replacing active tri-files. | S1 | accepted | Archived previous tri-files and added reference-only summary. |
| CF-F8 | post-review context validator | Whole-line negation handling let mixed malicious/guardrail lines bypass context safety. | S1 | accepted | Replaced whole-line skip with match-scoped negation and added mixed-negation fixture. |
| CF-F9 | post-review full profile | `post-bash` still emitted planning reminders for raw template/review-only records. | S1 | accepted | Reused active-plan/review-only checks for `post-bash`; full smoke asserts no output. |
| CF-F10 | post-review context scan scope | `code_review.md` was named as trigger but not scanned by default. | S2 | accepted | Added `code_review.md` to default context targets and verified direct output includes it. |
| CF-F11 | post-review campaign metrics | Metrics consistency allowed nonnumeric counts and unbounded ROI claim status. | S2 | accepted | Added integer/boolean/numeric/ROI enum validation and negative fixtures. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| CF-D1 | Add one curated context/reference validator instead of several new validators. | Covers prompt-injection-like and freshness checks while avoiding validator sprawl. |
| CF-D2 | Keep context/reference freshness report-only by default. | Avoids converting metadata hygiene into fast path process tax. |
| CF-D3 | Make full profile hook conservative about active task detection. | Prevents raw templates from becoming accidental active gates. |
| CF-D4 | Add template scale budget rather than splitting physical compact templates now. | Low-risk reduction of flow tax without creating template drift. |
| CF-D5 | Validate campaign metrics against role result artifacts. | Makes metrics auditable and prevents unsupported ROI claims. |
| CF-D6 | Keep campaign ROI fields as measurement, not success claims. | Real project benefit still requires longitudinal project data. |
| CF-D7 | Archive old root task under `.agents/tasks/` before switching root state. | Preserves summary-first history and keeps root tri-files current-task only. |
| CF-D8 | Treat post-implementation subagent findings as blocking until fixed or explicitly rejected. | The S1 findings exposed real bypasses that smoke-only validation missed. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `validator-map.md` | promote | updates | updated | CF-F2/CF-F3 | high | validator routing changes | Adds context/reference safety and freshness check without fast path default. |
| `validate-context-references.py` | promote | new | updated | CF-F2/CF-F3/CF-F8/CF-F10 | medium | prompt-injection-like or freshness false positive appears | Curated guardrail for context/reference files. |
| `task_plan.md` / `progress.md` templates | promote | updates | updated | CF-F1/CF-F5 | high | template scaling changes | Adds scale budget guidance to reduce standard-task flow tax. |
| `planning-hook.py` full profile | promote | updates | updated | CF-F1 | high | full profile hook behavior changes | Prevents raw template/review-only active-gate drift. |
| campaign metrics template / validator | promote | updates | updated | CF-F4/CF-F11 | medium | dynamic campaign metrics change | Adds auditable metrics consistency, numeric field validation, and ROI status limits. |
| eval/smoke fixtures | promote | updates | updated | CF-F6 | high | regression coverage change | Makes new rules repeatable and deterministic. |

## Reboot Facts
- Current active task is `20260613-context-reference-flow-tax-campaign-hardening`.
- Previous active task `20260612-mimo-agent-prompt-p0-p1` is archived under `.agents/tasks/20260612-mimo-agent-prompt-p0-p1/`.
- Implementation, post-review fixes, and local validation are complete.
- No business projects, global Codex Home, deploy, push, DB, or external-write surfaces are in scope.
- New context/reference and campaign metrics checks are deterministic validators/eval fixtures, not memory/runtime systems or second state sources.
