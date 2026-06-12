# Progress

## Current Status
- Active task id: `20260612-structural-index-codegraph-integration`

| item | value |
|---|---|
| active_task_id | `20260612-structural-index-codegraph-integration` |
| phase | completed |
| status | completed |
| last_updated | 2026-06-12 |
| summary | Structural Index is being tightened into a trial-ready model: CodeGraph read-only query is split from CodeGraph index/watch, query evidence must be source-confirmed, and automatic indexing remains blocked. |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| risk_tier | high | task_plan.md#Risk Tier | workflow source repo change |
| read_before_decide | done | local file review + prior research | existing Graphify docs/scripts/evals inspected |
| requirements_to_plan | used | task_plan.md | user approved implementation |
| test_first | used | behavior eval fixture | CodeGraph auto index/watch, staged `.codegraph`, raw structural packet and apply-local-exclude failures added before implementation |
| structural_index | query-existing / trial-index-codegraph split | templates / workflow-details / tooling-map / validator | read-only `graph-code-query` is separate from run-disabled `graph-code-index`; CodeGraph query evidence requires source confirmation |
| implementation | done | git diff | docs/templates/scripts/ignore/evals updated |
| behavior_eval | pass | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | includes CodeGraph no-auto-index/watch, overlay pollution, raw packet artifacts, apply local exclude |
| smoke | pass | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | includes Structural Index, Graphify compatibility and CodeGraph no-auto-index checks |
| workflow_eval | pass | `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | includes deterministic behavior runner |
| isolated_reviewer | completed | three read-only subagents | structural semantics, safety-overlay, fast-path/token-tax findings dispositioned |
| task_closeout | completed | final validators | no waivers |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| `starter-pack/project/AGENTS.md` | modified | Structural Index / CodeGraph strong routing and context budget boundaries |
| `starter-pack/project/.agents/references/workflow-details.md` | modified | Structural Index provider model and no-auto-index rules |
| `starter-pack/project/.agents/references/project-conventions.md` | modified | provider/status/cache policy |
| `starter-pack/project/.agents/references/tooling-map.md` | modified | split `graph-code-query` from `graph-code-index` |
| `starter-pack/project/.agents/templates/*.md` | modified | Structural Index fields and bootstrap checks |
| `starter-pack/project/.agents/skills/*/SKILL.md` | modified | project-context and requirements-to-plan use provider model |
| `starter-pack/project/.agents/scripts/*.py`, `*.sh` | modified | CodeGraph no-auto-index, read-only query, source confirmation validation and smoke coverage |
| ignore files and `apply-starter-pack.sh` | modified | exclude `.codegraph/` and `codegraph-out/` |
| eval fixtures | modified | CodeGraph auto index/watch and overlay pollution regressions |
| `codex_multi_project_final_total_v5.md` | modified | canonical total plan aligned with Structural Index provider model |
| `task_plan.md`, `progress.md`, `findings.md` | modified | root active task sync |

## Validation
| command | exit_code | result | artifact |
|---|---:|---|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/tooling-router.py starter-pack/project/.agents/scripts/classify-worktree-dirty.py starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py starter-pack/project/.agents/scripts/validate-role-review-packet.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | terminal output |
| `bash -n starter-pack/scripts/apply-starter-pack.sh starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/project/.agents/scripts/graphify-refresh.sh && sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | terminal output |
| `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | terminal output |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | terminal output |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass | terminal output |
| `tmpdir=$(mktemp -d); starter-pack/scripts/apply-starter-pack.sh --project-dir "$tmpdir/project" --profile full --merge-hooks; "$tmpdir/project/.agents/scripts/verify-workflow-smoke.sh"` | 0 | pass | temporary full-profile smoke |
| `git diff --check` | 0 | pass | terminal output |

## Role Review Summary
| role | trigger | packet | verdict | evidence level | disposition |
|---|---|---|---|---|---|
| structural-semantics | user-requested final multiagent review | subagent `019eb7f9-a402-7881-b72e-9e4043507219` | blocking S1 found then fixed | direct | accepted; fixed provider/status `trial` drift, CodeGraph metadata fields, README mode wording, Graphify-only residual terms |
| safety-overlay | user-requested final multiagent review | subagent `019eb7f9-c8cf-7261-88b7-7b95ccea60eb` | non-blocking S2/S3 found then fixed | direct | accepted; fixed nested local exclude, Graphify refresh CodeGraph cache exclusion, table-driven raw structural packet eval |
| fast-path-token-tax | user-requested final multiagent review | subagent `019eb7f9-e306-7233-aa79-13cf9e932666` | non-blocking S2/S3 found then fixed | direct | accepted; fixed CodeGraph no-watch eval, provider/status drift, total-plan residual wording |
| rule-consistency | user-requested pre-commit review | subagent `019eb960-30fd-78b2-a67e-67c0f830445c` | major findings found then fixed; final minor addressed | direct | accepted; fixed source_confirmed required semantics, trajectory CodeGraph mode, AGENTS wording, graph-code-map legacy comment |
| script-eval | user-requested pre-commit review | subagent `019eb960-a10b-7223-b563-a3468a530e50` | blocking findings found then fixed; final minor addressed | direct | accepted; fixed trial-index auto-index detection, provider=both confirmation, graph-code-query read-only policy, positive confirmed query fixture |
| quant-sync-risk | user-requested pre-sync review | subagent `019eb960-c2c4-7b02-929c-7b6cb3d54f03` | sync constraints identified | direct | accepted; sync must avoid --overwrite, --overwrite-references, --overwrite-gitignore; quant dirty worktree noted |
| quant-sync-validation | post-sync local validation | quant smoke | S1 false failure found then fixed | direct | accepted; smoke now accepts generated Structural Index excludes from `.git/info/exclude` when project `.gitignore` is protected |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | yes | not-needed |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user request: “开始高质量落地实施，完成后用多agent深度审核一次” |
| Allowed write scope | workflow source repo starter-pack/docs/evals/scripts/templates and root three files |
| Prohibited actions | business-project-write / deploy / push / global Codex Home modification |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Handoff
- Current phase: completed.
- Source repo is ready for a follow-up commit after quant sync compatibility fix.
- Quant sync is authorized and should use protected overlay sync; current quant tracked business changes must remain untouched.
