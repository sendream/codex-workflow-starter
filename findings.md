# Findings

## Active Task
- Active task id: `20260613-harness-p2-optional-eval`

## Context
- Source: user requested P2 repair/optimization under strict module-by-module subagent review.
- Boundary: workflow source repo only; no business project sync, no commit/push, no global Codex Home modification.
- Decision: add optional report/profile scaffolds that increase observability without adding default runner, gate, live eval, external model call, or second state source.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| P2-F1 | P2-A post-check | Tool surface report needed stronger proof that it does not scan business/source/runtime/cold data or execute runtime manifest commands. | S2/S3 | accepted | Added sha snapshot, fake HOME sentinel, runtime command non-execution checks, source exclusions. |
| P2-F2 | P2-A post-check | Optional report could accidentally be wired into hooks/ship-check/closeout/fast smoke later. | S2 | accepted | Smoke now asserts P2 reports are absent from default execution paths. |
| P2-F3 | P2-B pre-check | Benchmark should be static catalog/report only, not a runner or new state source. | S1 | accepted | Added static suite + report-only script with runner/gate/live/state/write rejections. |
| P2-F4 | P2-B post-check | `writes_default` should be required false, not merely absent/non-true; `codegraph-out` sentinel coverage missing. | S3 | accepted | Tightened schema and behavior fixture; reviewer confirmed closed. |
| P2-F5 | P2-C pre-check | Live eval should be implemented now only as explicit experiment profile/report scaffold; actual live eval runner deferred. | S1 | accepted | Added profile catalog/report and optional P2 case with hard no-runner/no-gate/no-external-default boundaries. |
| P2-F6 | P2-C post-check | Future top-level `live_llm=true` should be rejected explicitly. | S3 | accepted | Added `live_llm=false` catalog/report field and negative behavior fixture; reviewer confirmed closed. |
| P2-F7 | final flow-tax review | Optional P2 report tests were accidentally wired into default behavior eval/base smoke path. | S1 | accepted | Added `--include-optional-p2-reports`; default eval skips P2 report execution; smoke only checks no default hook/ship-check/closeout/fast-smoke wiring. |
| P2-F8 | final integration review | Optional P2 `case-*.md` files were still picked up by default case structure scan. | S2 | accepted | Moved optional P2 case docs to `.agents/evals/optional/p2-*.md` so default `case-*.md` scan ignores them. |
| P2-F9 | final security review | Explicit runtime manifest report echoed raw `name` / `capabilities` / `private_data` values. | S2 | accepted | Redacted runtime manifest output to hashes/counts/enums/status; added fake-secret behavior fixture and direct redaction smoke; security reviewer confirmed PASS. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| P2-D1 | P2 optional reports remain explicit command/report-only utilities, and their functional tests require `--include-optional-p2-reports`. | Prevents fast-path/default-eval tax and hidden workflow runners. |
| P2-D2 | P2-B benchmark catalog is static; `signal_ref` is never executed. | Avoids turning benchmark metadata into command execution. |
| P2-D3 | P2-C live eval remains profile-only and calibration-only. | Prevents uncalibrated LLM judges from becoming release blockers or CI gates. |
| P2-D4 | External evaluator profiles require standing/explicit opt-in and sanitized input kinds. | Avoids private data leakage and unauthorized external model use. |
| P2-D5 | P2 reports are indexed in `validator-map.md`, not root `AGENTS.md`. | Keeps root thin and preserves on-demand routing. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `tool-surface-budget-report.py` | promote | new | updated | P2-F1/P2-F2/P2-F9 | medium | plugin/skill/tool surface policy changes | Report-only inventory for optional capability surface with runtime manifest redaction. |
| `harness-benchmark-report.py` + benchmark catalog | promote | new | updated | P2-F3/P2-F4 | medium | benchmark taxonomy changes | Static coverage catalog for harness behavior benchmarks. |
| `live-eval-profile-report.py` + live profile catalog | promote | new | updated | P2-F5/P2-F6 | medium | live eval / external evaluator policy changes | Explicit experiment profile scaffold without runner/gate semantics. |
| `validator-map.md` | promote | updates | updated | P2-D5 | high | validator/report inventory changes | Adds optional P2 report rows and no-default-gate boundaries. |
| `workflow-details.md` / dynamic-agent plan | promote | updates | updated | P2-D3/P2-D4 | high | dynamic-agent / live-eval policy changes | Documents live eval experiment profile boundaries. |

## Reboot Facts
- Active task is `20260613-harness-p2-optional-eval`.
- P2-A, P2-B, and P2-C implementations are complete.
- Each P2 module had pre/post subagent review; P2-B/P2-C S3 hardening items were fixed and rechecked.
- Final multi-agent review completed; no remaining S0/S1/S2 after runtime manifest redaction fix.
- If committing later, all untracked P2 files must be included.
