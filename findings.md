# Findings

## Active Task
- Active task id: `20260608-archive-memory-layer-plan`

## Findings
| finding | evidence | decision |
|---|---|---|
| Completed task history needs a structural archive layer, not a new memory runtime. | Multi-agent review split 3 patch / 1 refactor, while `~/quant` showed many archives lacking summaries and many runs lacking top-level manifests. | Adopt a bounded archive/evidence/knowledge refactor plan; reject remote/vector/default memory runtime. |
| Small patches are insufficient for real projects with many completed tasks. | `~/quant` has dozens of archives and inconsistent summaries/manifests; missing summaries make history invisible to default summary-first search. | Define archive summary schema, archive hygiene validator, run manifest validator, and migration policy. |
| Full memory systems create second-state-source and privacy risks. | Security/token review warned that memory metadata can leak topology and hidden indexes can override three-file state. | Derived indexes may exist only under `.agent-state` and must be cache-like, explicit, and non-authoritative. |
| Existing workflow already has the correct core state split. | Root three files, `.agents/tasks`, `.agent-state/runs`, and `.agents/references` already exist as distinct lanes. | Preserve the lanes and harden their contracts instead of replacing them. |

## Decisions
| decision | result | reason |
|---|---|---|
| Create `docs/archive-memory-layer-refactor-plan.md` | accepted | establishes final detailed plan without prematurely changing workflow behavior |
| Implement validators in this task | rejected | user asked to write and submit the plan; implementation should be a separate task |
| Add remote/vector memory | rejected | high second-state-source, privacy, and token-cost risk |
| Make derived archive index authoritative | rejected | conflicts with root three files and summary-first archive policy |
| Use `~/quant` as first later migration target | accepted-later | it already exposes the archive/manifest/knowledge drift this plan addresses |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| Archive / memory layer refactor plan | promote | new doc | four-agent review plus `~/quant` signal | high | before implementing archive or run manifest validators | final plan defines bounded structural refactor and non-goals |
| MemPalace / Supermemory concepts | defer | design influence only | prior repo research | medium | if optional local derived index is considered | useful for summary-first retrieval and metadata freshness, not as runtime |
| Business project migration | defer | separate task | `~/quant` observation | high | after base starter-pack implementation lands | avoid mixing plan commit with business archive migration |

## Reboot Facts
- 当前 active task：`20260608-archive-memory-layer-plan`。
- 当前阶段：implementation.
- 当前授权：允许在 `/home/lsy/code/codex-workflow` 写入方案文档并更新根三文件，然后提交推送。
- 禁止范围：不修改业务项目、不实现 validators、不改 Codex Home、不引入 memory runtime。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
