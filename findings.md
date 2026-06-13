# Findings

## Active Task
- Active task id: `20260613-harness-p0-refactor`

## Context
- Source: user requested high-quality implementation of the harness refactor plan with subagent review before and after each module.
- Boundary: workflow source repo only; no business project sync, no commit/push, no global Codex Home modification.
- Decision: implement P0/P1 hardening without adding a runner, memory runtime, second state source, or default live eval.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| HR-F1 | module A pre-check | Existing docs cover external content boundary, but behavior eval lacked MCP/tool output/reviewer/log authorization fixture. | S1 | accepted | Added validator, case-54, and behavior fixtures. |
| HR-F2 | module A post-check | case-54 was not in `REQUIRED_CASES`. | S2 | accepted | Added to `run-workflow-evals.sh`. |
| HR-F3 | module B pre-check | eval taxonomy and stale assumptions were planned but not implemented. | S1 | accepted | Added taxonomy to `validator-map.md` and register to `workflow-details.md`. |
| HR-F4 | module B post-check | stale register smoke did not lock live-eval/dynamic-runner boundary. | S3 | accepted | Added smoke marker. |
| HR-F5 | module C pre-check | Structural Index boundaries are sufficient, but pilot effect metrics had no light landing zone. | S2 | accepted | Added optional `Structural Index Pilot Effect` table to progress template. |
| HR-F6 | module C post-check | pilot-effect smoke checked presence but not non-gating wording. | S3 | accepted | Added smoke marker for non-gating/optional boundary. |
| HR-F7 | final complexity review | external content validator trigger wording was too broad for ordinary docs lookup. | S2 | accepted | Narrowed validator-map trigger to actionable command/authorization/contract conversion or authority-like text. |
| HR-F8 | final safety review | validator checked root boundary after reading input. | S2 | accepted | Moved root/symlink boundary check before JSON load and added regression fixture. |
| HR-F9 | final validation review | command-like summary without `ignored_instruction` lacked direct regression coverage. | S3 | accepted | Added fixture and summary-pattern check. |
| HR-F10 | final validation review | new required files are untracked. | S1 | accepted as commit risk | No staging requested; final handoff must warn that later commit must include untracked files. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| HR-D1 | Keep external content validator explicit-artifact-only. | Avoid raw log scanning and false positives. |
| HR-D2 | Put eval taxonomy in `validator-map.md`, not a new file. | It is classification metadata for existing validators. |
| HR-D3 | Put stale-assumption register in `workflow-details.md`, not templates. | It is reference-only review input, not per-task state. |
| HR-D4 | Add Structural Index Pilot Effect only to `progress.md`. | It records execution-time value/cost, not planning input. |
| HR-D5 | Fix final reviewer S2/S3 immediately before closeout. | Safety boundary and flow-tax trigger wording affect long-term workflow quality. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `validate-external-content-boundary.py` | promote | new | updated | HR-F1/HR-F8/HR-F9 | high | external content boundary changes | Explicit artifact validator for untrusted external content authority. |
| `validator-map.md` | promote | updates | updated | HR-F3/HR-F7 | high | validator trigger changes | Adds eval taxonomy and narrows external-content boundary trigger. |
| `workflow-details.md` | promote | updates | updated | HR-F3 | high | harness assumptions change | Adds stale-assumption register as reference-only review input. |
| `progress.md` template | promote | updates | updated | HR-F5/HR-F6 | medium | Structural Index trial policy changes | Optional pilot effect table for value/cost signals. |
| `case-54`, `case-55`, behavior eval | promote | updates | updated | HR-F1/HR-F3/HR-F8/HR-F9 | high | eval coverage changes | Protects external content boundary and taxonomy/register boundaries. |

## Reboot Facts
- Active task is `20260613-harness-p0-refactor`.
- Module A/B/C pre-check and post-check subagents completed.
- Final multi-agent review completed; S2/S3 findings were fixed and revalidated.
- Current remaining operational risk: untracked new files must be included if the user later requests commit/push.
