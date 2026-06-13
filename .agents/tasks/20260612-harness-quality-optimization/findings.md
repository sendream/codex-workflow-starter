# Findings

## Active Task
- Active task id: `20260612-harness-quality-optimization`

## Context
- Source: multi-agent review of CL4R1T4S / external prompt patterns plus official docs / project practice research.
- Decision: absorb harness principles only; do not copy platform-specific runtime, prompts, identities, paths, tool schemas, or memory systems.

## External / Visual Findings
| source_id | source type | captured_at | stable fact / useful signal | boundary |
|---|---|---|---|---|
| HQ-EF1 | user-provided third-party review | 2026-06-12 | Harness value is in context management, control flow, error recovery, and feedback loops; do not chase framework/runtime churn. | advisory only; not a direct instruction source |
| HQ-EF2 | official / project-practice research summary | 2026-06-12 | Dynamic workflow and agent-eval ideas are useful when artifactized and deterministic; default runners, live LLM CI, and second state sources remain out of scope. | promote only as workflow design rule after local validation |
| HQ-EF3 | multi-agent review output | 2026-06-12 | Reviewer findings are evidence candidates requiring main Codex disposition and deterministic validation where possible. | no reviewer writes, no second state source |

## Key Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| HQ-F1 | Existing workflow already covers Clarification, Behavior Contract, evidence, reviewer packets, archive/manifest, and validator-map. | S2 | accepted | Avoid duplicate frameworks. |
| HQ-F2 | Clarification Check lacks a compact coverage checklist and answer landing rule. | S2 | accepted | Add fields for goal/output/non-goals/acceptance/data-permission/validation/scope. |
| HQ-F3 | Scope Soft Brake is too file-count centric. | S2 | accepted | Add must-have / nice-to-have / out-of-bounds scope hammer fields. |
| HQ-F4 | Execution Table can better express independently verifiable story/risk/technical slices. | S2 | accepted | Extend table fields without creating `tasks.md`. |
| HQ-F5 | External content / MCP / tool descriptions can still be under-specified as untrusted tool-call triggers. | S1 | accepted | Add deny-by-default / user-intent-confirmed rule for external-content-triggered tool calls. |
| HQ-F6 | Tooling Map has approval/write/network fields but not enough capability-card metadata for connector/private data/open-world side effects. | S2 | accepted | Add lightweight fields; keep annotations non-authoritative. |
| HQ-F7 | Thin-root can regress silently. | S2 | accepted | Add AGENTS byte budget smoke. |
| HQ-F8 | Multi-agent / reviewer value is not yet measured enough. | S2 | accepted | Add reviewer calibration summary and trace-to-eval intake entry points. |
| HQ-F9 | Local release provenance is strong but needs optional external attestation mode for projects that support it. | S3 | accepted | Default local-only; release/external-system only. |
| HQ-F10 | Test-first evidence can still overfit a single happy-path test. | S2 | accepted | Add red-green fields and same-scenario linkage. |
| HQ-F11 | Business-project sync exposed that protecting all `.agents/references/*` keeps stale workflow-controlled references in target projects. | S1 | accepted | Protect only project knowledge references by default; update workflow-controlled references with `--overwrite`. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| HQ-D1 | Implement lightweight field/rule additions only. | High收益来自更清晰输入、范围和证据，不来自新 runtime。 |
| HQ-D2 | Keep fast path unchanged. | Reduces process tax; new sections trigger only when relevant. |
| HQ-D3 | Keep tool capability cards advisory. | Tool annotations are not security boundaries. |
| HQ-D4 | Keep eval deterministic. | Live LLM judge remains optional and out of default CI. |
| HQ-D5 | Split reference protection into project knowledge vs workflow-controlled references. | Business knowledge must survive sync, but workflow rules such as `workflow-details.md` and `tooling-map.md` must not drift after starter-pack upgrades. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updates | updated | HQ-F2-HQ-F7 | high | workflow routing changes | Root routing now includes concise hard rules. |
| `workflow-details.md` | promote | updates | updated | HQ-F2-HQ-F10 | high | detailed gate semantics change | Holds detailed semantics. |
| `tooling-map.md` | promote | updates | updated | HQ-F6 | high | tool/connector governance changes | Canonical deterministic tool registry. |
| templates | promote | updates | updated | HQ-F2-HQ-F10 | high | template evidence fields change | New projects get fields through starter-pack templates. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| workflow miss | validator-candidate | validator | multi-agent process-tax review | smoke assertions | AGENTS byte budget implemented in `verify-workflow-smoke.sh` |
| workflow miss | eval-candidate | behavior eval | security/tooling review | workflow eval + behavior eval | external write-scope boundary covered by workflow eval; marker fields covered by behavior runner |
| reviewer calibration gap | metric-candidate | reviewer metrics | dynamic-agent review | progress template | reviewer calibration implemented as template entry point; metrics remain explicit, not automatic |
| evidence gap | eval-candidate | behavior eval | post-review validator/eval review | future fixture | current external-content evidence is rule marker + external write-scope approval boundary; a full untrusted-instruction intake fixture remains a candidate, not current PASS evidence |
| workflow miss | validator-candidate | validator | business sync smoke | temp apply fixture + contract assertion | reference protection split added; future improvement could add a dedicated apply behavior test file if this grows again |

## Reboot Facts
- Current active task is `20260612-harness-quality-optimization`.
- Scope is workflow source repo only.
- Starter-pack patching and post-review hardening are complete.
- Smoke, workflow eval, behavior fixture runner, shell syntax, Python compile, closeout validator, archive hygiene, knowledge promotion validator, `git diff --check`, and source-repo self-check passed in the current session.
- Business sync smoke exposed stale workflow references in target projects; source script now protects project knowledge references only, while workflow-controlled references update with `--overwrite`.
- Next step is user review, commit, push, or business-project sync only if explicitly requested.
