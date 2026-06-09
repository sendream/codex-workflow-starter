# Findings

## Active Task
- Active task id: `20260609-quant-feedback-loop-hardening`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| QF-F1 | Quant showed run manifest validation can false-positive on redacted `secret-scan-*` report artifacts. | S1 | accepted | Fix validator narrowly; reports must be run-local and explicit scan reports. |
| QF-F2 | Archive hygiene needs strict schema for new archives but legacy archive warnings must not block unrelated work. | S1 | accepted | Add required `acceptance_or_scenario_ids`, status enum, knowledge promotion enum, and behavior tests. |
| QF-F3 | `search-workflow-history.py` had executable / CLI usability drift risk. | S2 | accepted | Keep positional query as sole main API and add executable smoke/eval. |
| QF-F4 | Real task feedback is useful but can become a second backlog or auto-generation queue. | S1 | accepted | Add candidate-only section and validator anti-tracker checks. |
| QF-F5 | Previous root active task was completed and should not remain current. | S1 | accepted | Archived under `.agents/tasks/20260609-source-workflow-self-check/` and reset root three files. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| QF-D1 | Fix `validate-run-manifest.py`, not tooling-router or scan command naming. | The bug is manifest validation semantics, not the scan artifact producer. |
| QF-D2 | Do not support `search-workflow-history.py --query`. | A second CLI shape increases maintenance drift; docs/evals use positional query. |
| QF-D3 | Extend `validate-knowledge-promotion.py` instead of adding a new feedback validator. | Keeps feedback loop in findings and avoids a new state/gate surface. |
| QF-D4 | Do not auto-create eval/reference/skill from Real Task Feedback. | Candidate signals need explicit future workflow maintenance. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `.agents/references/workflow-details.md` | promote | updates | updated | quant validation + multi-agent review | high | when feedback loop or archive/run manifest policy changes | Added general rules for scan report artifacts, archive staging, and Real Task Feedback Loop. |
| `.agents/templates/findings.md` | promote | updates | updated | quant validation + feedback reviewer | high | when findings template changes | Added candidate-only Real Task Feedback Loop. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| validator false-positive | validator-candidate | validator | quant run manifest false positive on `secret-scan-*` report paths | not-needed | implemented in this task |
| workflow miss | eval-candidate | behavior eval | quant archive/history gaps and multi-agent review | not-needed | implemented in this task |
| knowledge drift | knowledge-candidate | reference | quant evidence showed feedback loop was implicit, not validated | not-needed | implemented in this task |

## Reboot Facts
- Current active task is `20260609-quant-feedback-loop-hardening`.
- Previous task `20260609-source-workflow-self-check` is archived under `.agents/tasks/20260609-source-workflow-self-check/`.
- No business projects should be modified for this task.
- Do not commit or push unless the user later requests it.
