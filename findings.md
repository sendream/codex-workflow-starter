# Findings

## Active Task
- Active task id: `20260622-source-root-typed-evidence-hardening`
- Status: validating

## Context
- Source: recurring real-project observations around active-task archive drift, missing run manifests, source-root ambiguity, CodeGraph / Structural Index evidence confidence, and release-source provenance drift.
- Boundary: workflow source repo only; no business project writes or sync in this task.
- Method: read-only multi-agent precheck plus direct implementation in starter-pack templates, references, validators, smoke, and behavior evals.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Source roots were implicit, so generated/runtime/archive directories could be confused with real source roots during closeout or structural-index use. | S1 | accepted / add Source Root Registry and Source Roots touched closeout | templates + closeout validator + smoke |
| F2 | Commit refs, push refs, source-file refs, waivers, and run manifests were too easy to conflate in evidence tables. | S1 | accepted / add typed evidence refs and reject non-run refs as `run_id` | closeout validator + behavior eval |
| F3 | Release-source packet validation needed a clear current-worktree mode versus historical archive audit mode. | S1 | accepted / default drift check plus explicit `--historical-packet` mode | release validator + behavior eval |
| F4 | Structural Index / Graphify / CodeGraph results can reduce search cost but should not become final evidence without source/test confirmation. | S2 | accepted / add query-plan, per-root freshness, and source-confidence rules | templates + docs + smoke |
| F5 | Long tasks need a visible active slice / rollover checkpoint, but a runner would add unnecessary state and flow-tax. | S2 | accepted / add lightweight template fields and docs only | progress template + workflow-details |
| F6 | First eval/smoke failure came from case-file format, not from the new validator semantics. | S3 | accepted / fix case-57 headings | workflow eval + smoke |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Use Source Root Registry as a stable boundary reference and `progress.md#Source Roots / Repos Touched` as per-task closeout state. | Avoids scanning generated/runtime/archive areas while keeping current task state in the existing three-file chain. |
| D2 | Add typed evidence parsing without creating a new evidence ledger. | Preserves Final Evidence Ledger and Run Evidence as current evidence surfaces while preventing ID-type confusion. |
| D3 | Make release-source current-worktree validation the default and require explicit `--historical-packet` for archive audits. | Prevents stale release packets from being treated as current readiness evidence. |
| D4 | Keep CodeGraph / Structural Index as candidate evidence until source/test confirmed. | Lowers token cost without letting structural tools replace verification. |
| D5 | Add active slice / rollover fields in `progress.md`, not a workflow runner. | Gives long-task hygiene without introducing a second state source or orchestration layer. |
| D6 | Keep business project sync out of this task. | User asked to repair workflow source; business sync requires explicit target-project action. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `project-conventions.md` | promote | updates | updated | F1,F4 | high | source-root or structural-index policy changes | Adds Source Root Registry and per-root Structural Index / CodeGraph governance. |
| `workflow-details.md` | promote | updates | updated | F1-F5 | high | closeout / evidence / Structural Index changes | Defines source-root closeout, typed evidence refs, source confidence, and active slice rollover. |
| `task_plan.md` template | promote | updates | updated | F1,F4 | high | planning template changes | Adds Affected Source Roots and Structural Index Query Plan. |
| `progress.md` template | promote | updates | updated | F1,F4,F5 | high | progress / closeout changes | Adds Source Roots touched, source confidence, active slice and rollover fields. |
| `validate-task-closeout.py` | promote | updates | updated | F1,F2 | high | closeout validator changes | Enforces source-root closeout and typed evidence distinctions in strict mode. |
| `validate-release-artifact-source.py` | promote | updates | updated | F3 | high | release-source validation changes | Detects current source drift and supports explicit historical packet audits. |
| `run_behavior_evals.py` / case 57 | promote | updates | updated | F1-F4 | high | behavior eval changes | Adds deterministic regression coverage for the new closeout and release-source semantics. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| evidence gap | already-covered | validator | validator-gap | quant/kxxwpt/fish_asr/kxslyy reviews summarized by user and prior audits | completed tasks keep active state concise and source evidence typed | previous workflow allowed repeated ambiguity between task archive, run manifest, and source refs | current | source-root-typed-evidence-hardening | 2026-06-22 | future complex/high/release tasks | current workflow source task | case-57-source-roots-and-typed-evidence | not-needed | fixed at starter-pack level, not project-specific |

## Reboot Facts
- Current active task is `20260622-source-root-typed-evidence-hardening`.
- Main repair: Source Root Registry / touched roots, typed evidence refs, release-source current-vs-historical validation, Structural Index / CodeGraph source confidence, and active slice rollover.
- Validation already passed locally for py_compile, shell syntax, workflow evals, and workflow smoke before final root three-file sync.
- Remaining validation: final `git diff --check` and optional self-check before final response.
