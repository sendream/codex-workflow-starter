# Findings

## Active Task
- Active task id: `20260608-archive-memory-layer-p0`

## Findings
| finding | evidence | decision |
|---|---|---|
| `fast path` was incorrectly listed as a `risk_tier` in the plan schema. | Multi-agent architecture review and local grep of `docs/archive-memory-layer-refactor-plan.md`. | Split `task_path` from `risk_tier`; keep Risk Tier as `low / standard / high / release`. |
| Base profile lacked `task_archive.md` while full profile had an older template. | `rg --files starter-pack/project/.agents/templates starter-pack/profiles/full/project/.agents/templates`. | Add base task archive template and sync full profile template. |
| Completed archive hygiene was documented but not machine-checked. | `.agents/tasks/README.md` required `summary.md`; no validator-map entry or script existed. | Add `validate-task-archive-hygiene.py` and behavior fixtures. |
| Run evidence manifests were produced by tooling-router but not schema-validated. | `tooling-router.py` writes manifest with `ids.run_id`; no generic run manifest validator existed. | Add `validate-run-manifest.py`, accepting `run_id` or `ids.run_id`. |
| Search history allowlist was correct but needed stricter diagnostics and reference-only snippet framing. | `search-workflow-history.py` only searched summary/manifest but returned raw snippets. | Add strict archive option, metadata filters, child manifest allowlist, and reference-only snippet prefix. |
| Knowledge Promotion needed `already-promoted` and stronger anti-tracker protection. | Multi-agent review warned defer/candidate can drift and tracker semantics create a second state source. | Extend validator while keeping structural-only behavior. |
| Reviewer assessment preferred signals could be over-triggered by arbitrary negative constraint text. | Multi-agent review and prior business-project findings. | Restrict preferred signal search to structured risk/reviewer/release/waiver sections. |
| Post-implementation multi-agent acceptance review found run manifest strictness gaps. | Archive/run manifest reviewer reported missing run_id fallback, missing sha256 check, unclear relative path semantics, and broad token matching. | Fixed strict run_id/sha256 checks, accepted manifest-dir-relative paths, and narrowed token-sensitive matching to credential-like path components. |
| Post-implementation multi-agent acceptance review found eval coverage gaps. | Eval/smoke reviewer reported missing invalid-risk-tier, current-missing-manifest, broad forbidden artifact, full smoke, and validator-map guards. | Added behavior fixtures and smoke checks before commit. |
| Post-implementation multi-agent acceptance review found governance handoff drift. | Workflow governance reviewer reported AMLP0-A5 still said root validator pending after PASS and artifact existence wording ambiguity. | Fixed progress note and validator-map current-run command/wording. |

## Decisions
| decision | result | reason |
|---|---|---|
| Implement P0 archive/run manifest validators now | accepted | closes existing documented but unenforced gaps |
| Put behavior eval in same batch as validators | accepted | prevents paper validators without regression coverage |
| Retroactively fail old archives/runs | rejected | legacy data must warn first; strict only for new/current evidence |
| Replace release source validator with run manifest validator | rejected | release provenance and normal run evidence are different contracts |
| Add memory runtime / vector DB / remote memory | rejected | high second-state-source, token, and privacy risk |
| Modify business repositories now | rejected | migration is P2 and requires explicit target authorization |
| Use formal Role Review Packet for this post-implementation review | rejected | user requested review before commit, but this was not a Policy-Auto high/release role-review gate; recording in `Multi-Agent Acceptance Review` avoids pretending packet validation occurred |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `validate-task-archive-hygiene.py` | promote | new | updated | multi-agent review + starter-pack gap | high | archive schema changes | new structural guard for completed task archives |
| `validate-run-manifest.py` | promote | new | updated | multi-agent review + tooling-router manifest gap | high | run manifest schema changes | new structural guard for normal run evidence |
| `task_archive.md` template | promote | updates | updated | schema correction finding | high | archive summary schema changes | base/full template now defines reference-only archive summary |
| `search-workflow-history.py` | promote | updates | updated | summary-first search review | high | history search behavior changes | search now frames snippets as reference-only |
| Business archive migration | defer | not-needed | deferred | P2 rollout plan | high | after base P0 is validated and synced | business repo migration intentionally out of scope |

## Reboot Facts
- 当前 active task：`20260608-archive-memory-layer-p0`。
- 当前阶段：completed.
- 当前授权：允许修改 `/home/lsy/code/codex-workflow` starter-pack archive/memory validators, templates, docs, evals, smoke, and root three files。
- 禁止范围：不修改业务项目、不改 Codex Home、不引入 memory runtime、不做 business archive migration。
- 已完成验证：python/shell syntax、behavior eval、workflow eval、base smoke、full profile smoke、multi-agent acceptance review、post-review validation。
- 待完成验证：not-needed.
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
