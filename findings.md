# Findings

## Active Task
- Active task id: `20260612-structural-index-codegraph-integration`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| SI-F1 | Graphify was the only named structural provider, so adding CodeGraph without a provider abstraction would create parallel / conflicting rules. | S1 | accepted-completed | Introduced Structural Index provider fields and docs. |
| SI-F2 | CodeGraph local caches such as `.codegraph/` can become context/Git pollution if not excluded like Graphify outputs. | S1 | accepted-completed | Added ignore/copy/dirty/overlay/apply protections. |
| SI-F3 | tooling-router and workflow trace previously guarded Graphify auto refresh but did not explicitly reject CodeGraph auto index/watch paths. | S1 | accepted-completed | Added CodeGraph run-disabled routing, no-watch marker and behavior evals. |
| SI-F4 | Total plan document still used Graphify-only language and could mislead cold-start readers. | S2 | accepted-completed | Updated to Structural Index / Graphify / CodeGraph language. |
| SI-F5 | Fast path could be harmed if Structural Index becomes implicitly loaded. | S2 | accepted-completed | Docs keep fast/low default `none`; multi-agent review confirmed no default load path. |

## Multi-Agent Review Findings
| id | reviewer | severity | finding | disposition |
|---|---|---|---|---|
| SI-REV-1 | structural-semantics | S1 | `trial` appeared as both provider and status. | accepted; provider is now `none / graphify / codegraph / both`, `trial` is status only. |
| SI-REV-2 | structural-semantics | S2 | CodeGraph freshness / trial metadata had no explicit project-conventions fields. | accepted; added CodeGraph metadata path, last query/index status and freshness rule fields. |
| SI-REV-3 | structural-semantics | S2 | README described CodeGraph as if it shared Graphify refresh semantics. | accepted; README now distinguishes Graphify refresh from CodeGraph explicit trial index/watch. |
| SI-REV-4 | structural-semantics | S3 | Total plan and common-pitfalls retained Graphify-only terminology. | accepted; renamed to Structural Index / Graphify / CodeGraph where generic. |
| SI-REV-5 | safety-overlay | S2 | Existing-project local exclude missed nested `.codegraph/` and `codegraph-out/`. | accepted; added nested patterns to apply and overlay validator; added behavior eval for protected `.gitignore`. |
| SI-REV-6 | safety-overlay | S3 | Graphify refresh source scanning did not explicitly exclude CodeGraph caches. | accepted; graphify-refresh now refuses/excludes `.codegraph/` and `codegraph-out/`; smoke asserts it. |
| SI-REV-7 | safety-overlay | S3 | Role packet raw structural artifact eval only covered `.codegraph/index.db`. | accepted; added table-driven cases for `.codegraph`, `codegraph-out`, `graphify-out/graph.json`, root `graph.json`. |
| SI-REV-8 | fast-path-token-tax | S2 | CodeGraph no-watch coverage was weaker than no-index. | accepted; added CodeGraph watch marker and trajectory forbidden events. |
| SI-REV-9 | fast-path-token-tax | S3 | Root three files had stale refresh-style wording for CodeGraph. | accepted; changed to auto index/watch. |
| SI-REV-10 | script-eval | S1 | `trial-index-codegraph` did not reject `auto index` / `automatic indexing`; fixture still hit old `refresh-and-query` path. | accepted; validator now rejects auto index / automatic indexing / watch, and behavior fixture uses `trial-index-codegraph`. |
| SI-REV-11 | script-eval / rule-consistency | S1 | CodeGraph `query-existing` only rejected literal `source_confirmed=no`; missing / unknown and provider `both` could pass. | accepted; validator now requires `source_confirmed=yes` for CodeGraph / both query evidence and has positive / negative fixtures. |
| SI-REV-12 | script-eval | S2 | `graph-code-query` could run if registry mislabeled a writing/indexing command. | accepted; tooling-router now rejects non-read-only, internet/remote, index/watch/sync/cache-path commands for `graph-code-query`. |
| SI-REV-13 | rule-consistency | S3 | Legacy `graph-code-map` alias remained unclear. | accepted; retained only as migration alias with inline comment; new docs use `graph-code-query` / `graph-code-index`. |
| SI-REV-14 | quant-sync-risk | S1 | Syncing quant with `--overwrite` or `--overwrite-references` could wipe hooks or project knowledge. | accepted; quant sync must use default protected copy plus `--profile full --merge-hooks`, never overwrite references/gitignore. |
| SI-REV-15 | quant-sync validation | S1 | Existing-project sync protects `.gitignore` and writes CodeGraph excludes to `.git/info/exclude`, but smoke only accepted `.gitignore`, causing a false failure. | accepted; `verify-workflow-smoke.sh` now accepts either project `.gitignore` or local exclude for generated Structural Index outputs. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| SI-D1 | Model Graphify and CodeGraph as providers under `Structural Index`, not as separate workflow gates. | Keeps one decision surface and avoids duplicate trigger logic. |
| SI-D2 | Keep Graphify refresh scripts; do not install or run CodeGraph by default. | Graphify already has controlled refresh; CodeGraph should first be a project-level explicit trial or read-only query provider. |
| SI-D3 | Treat `.codegraph/` and `codegraph-out/` as generated local cache. | Prevents token pollution, accidental staging, and reviewer packet bloat. |
| SI-D4 | Add deterministic negative evals before finalizing. | Prevents “docs only” integration and catches auto-index regressions. |
| SI-D5 | Split CodeGraph into `graph-code-query` and `graph-code-index`. | Query can be a controlled read-only trial capability; index/watch is a cache-writing risk action and must stay explicit. |
| SI-D6 | Require source confirmation for CodeGraph query evidence. | CodeGraph is a structural locator, not a fact source or release evidence source. |
| SI-D7 | Keep `graph-code-map` as a commented migration alias only. | Existing business projects may still have old tooling-map rows; alias avoids immediate breakage while docs and new templates use split classes. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | SI-F1 / SI-F3 | high | when Structural Index provider rules change | Canonical detailed workflow rule. |
| `starter-pack/project/.agents/references/project-conventions.md` | promote | updates | updated | SI-F1 / SI-F2 | high | when provider/cache policy changes | Project-specific provider facts live here. |
| `starter-pack/project/.agents/references/tooling-map.md` | promote | updates | updated | SI-F3 | high | when tooling-router tool classes change | Deterministic tool routing boundary. |
| `starter-pack/project/.agents/templates/task_plan.md` and `progress.md` | promote | updates | updated | SI-F1 | high | when workflow routing fields change | New tasks should use Structural Index fields. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| workflow miss | eval-candidate | behavior eval | SI-F2 | `run_behavior_evals.py` | staged `.codegraph/index.db`, `codegraph-out`, and nested `.codegraph` must be blocked |
| workflow miss | eval-candidate | behavior eval | SI-F3 | `run_behavior_evals.py` / `run-workflow-evals.sh` | default CodeGraph auto index/watch must be rejected |
| workflow miss | eval-candidate | behavior eval | SI-REV-5 | `run_behavior_evals.py` | apply local exclude must hide nested CodeGraph caches when `.gitignore` is protected |
| workflow miss | eval-candidate | behavior eval | SI-REV-7 | `run_behavior_evals.py` | role-review packet must reject raw Structural Index artifacts |
| workflow miss | eval-candidate | behavior eval | SI-REV-10 / SI-REV-11 | `run_behavior_evals.py` | trial-index auto-index and unconfirmed CodeGraph query must be rejected; confirmed query must pass |
| workflow miss | eval-candidate | tooling-router eval | SI-REV-12 | `run-workflow-evals.sh` | read-only CodeGraph query must pass; non-read-only / indexing query command must not run |
| workflow miss | eval-candidate | smoke | SI-REV-15 | `verify-workflow-smoke.sh` | existing projects may satisfy generated Structural Index excludes through `.git/info/exclude` when `.gitignore` is protected |

## Reboot Facts
- Current active task is `20260612-structural-index-codegraph-integration`.
- Scope is workflow source repo first; user authorized sync to quant after commit.
- Latest validation passed after addressing pre-commit multi-agent findings and quant sync smoke compatibility.
- Next steps: commit, push, re-sync updated smoke to `/home/lsy/quant`, then rerun quant smoke.
