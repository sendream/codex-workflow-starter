# Task Plan

## Active Task Snapshot
- Current task: `20260524-hermes-inspired-workflow-hardening`
- User request: implement the accepted Hermes-inspired workflow optimizations while keeping the workflow starter free of Hermes runtime, persistent memory, gateway, cron, YOLO approval, and default worker delegation.
- Current phase: closed.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: modifies core templates, validators, smoke/eval coverage, and workflow guidance; no business source, deployment, auth, DB, or release artifact changes.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| HI-A1 | Repeated failures must produce auditable loop health instead of blind retries. | `Execution Loop Health` template and validator exist; eval covers valid and invalid repeated-failure cases. | smoke + behavior eval |
| HI-A2 | Compaction and handoff summaries must not become active task instructions. | workflow docs and progress template mark archived summaries as reference-only. | smoke + docs inspection |
| HI-A3 | Long tool output must be artifactized instead of pasted into three files. | `Large Output Policy` documents thresholds and manifest requirements. | docs inspection + smoke |
| HI-A4 | Sensitive guard must always block hardline destructive commands. | hardline block layer exists and eval verifies block without strict flag. | behavior eval |
| HI-A5 | Skill curation and history search must stay read-only. | report/search scripts exist and are documented as non-mutating. | smoke + syntax |
| HI-A6 | Over-claiming completion must be caught by deterministic evals. | behavior eval rejects PASS without evidence and WAIVED without matching waiver. | behavior eval |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| HI-S1 | agent on high-risk task | same command/tool has failed twice | progress is updated | loop health records signature and changed strategy or blocker | changed_strategy=no with no blocker fails | HI-A1 | validator | command | PASS |
| HI-S2 | new session after compaction | archived summary exists | session resumes | summary is treated as reference-only; active task comes from three files | old request overrides current task | HI-A2 | smoke/docs | grep + smoke | PASS |
| HI-S3 | validator/tool emits large output | output exceeds policy threshold | evidence is recorded | progress links manifest/artifact instead of long log | pasted long logs in three files | HI-A3 | docs | grep | PASS |
| HI-S4 | sensitive command hook | destructive root removal is proposed | guard runs | hardline block returns decision=block without strict flag | warning-only for hardline command | HI-A4 | behavior eval | command | PASS |
| HI-S5 | workflow maintainer | skill/history signals are needed | report/search scripts run | scripts only print report/search results and do not write state | auto-create skill or raw-log search | HI-A5 | syntax/smoke | command | PASS |
| HI-S6 | agent claims completion | evidence/waiver is missing | eval runs | validator rejects PASS/WAIVED over-claim | evidence-free success | HI-A6 | behavior eval | command | PASS |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| HI-A1 loop health | HI-S1 | command | `validate-execution-loop-health.py` valid/invalid fixtures | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/python-behavior-evals.stdout` |
| HI-A2 reference-only compaction | HI-S2 | grep/smoke | progress template + workflow details + smoke | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/base-smoke.stdout` |
| HI-A3 large output policy | HI-S3 | grep/smoke | workflow details + README + smoke | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/base-smoke.stdout` |
| HI-A4 hardline sensitive guard | HI-S4 | command | Python behavior fixture | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/python-behavior-evals.stdout` |
| HI-A5 read-only curator/search | HI-S5 | syntax/smoke | script syntax + docs | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/skill-curator-report.json`, `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/search-workflow-history.json` |
| HI-A6 over-claim eval | HI-S6 | command | Python behavior fixture | block | `.agent-state/runs/20260524-hermes-inspired-workflow-hardening/outputs/python-behavior-evals.stdout` |

## Negative Constraints
- Do not install, vendor, or depend on Hermes Agent runtime.
- Do not add SQLite session DB, persistent memory, gateway, cron, YOLO approval, or default worker subagent delegation.
- Do not make skill curation or history search mutate workflow files.
- Do not change business projects in this task.
- Do not weaken fast path or make Execution Loop Health mandatory for ordinary one-shot low-risk tasks.

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance update, but no business code, deployment, auth, DB, external-system write, or release artifact.
- Fallback: deterministic smoke/eval/contract validators.
