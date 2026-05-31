# Task Plan

## Active Task Snapshot
- Active task id: `20260531-agent-harness-etclovg-hardening`
- Current task: `20260531-agent-harness-etclovg-hardening`
- User request: 按论文式 Agent Harness 审查结论修复当前 workflow 的工具权限、证据、release-source、active task、overlay 和上下文污染边界。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 修改 starter-pack 脚本、模板、hook、eval/smoke 和根三文件；影响后续项目工作流执行边界。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| AHE-A1 | tooling-router 不得只信 registry 的 `Approval` 字段。 | `repo-write`、`external-write`、`internet`、`remote`、`ci` 等高权限工具即使漏写 `Approval: required`，也必须进入 approval-required，不执行命令。 | workflow eval |
| AHE-A2 | sensitive-command-guard 必须能在 hook 和手工 validator-map 两种路径中工作。 | 支持 `--strict -- <command>` 和 `--root <path> --strict -- <command>` CLI，同时 full profile `pre-bash` 不再被 hook lock 跳过。 | syntax / smoke / manual CLI check |
| AHE-A3 | release-source strict trigger 不能只依赖 gate 自述字段，也不能被普通 evidence `artifact` 误触发。 | 明确 `dist/jar/container/deploy package` 构建信号会触发 strict failure；普通 `artifact` 证据措辞不会触发 release artifact gate。 | Python behavior eval / workflow eval |
| AHE-A4 | PASS 证据不能只是弱口头字段。 | Final Evidence Ledger 的 PASS 需要可复核 artifact/manifest/API/screenshot/trace 路径、sha256 或明确 manual note；`artifact=pytest passed locally` 不能通过。 | Python behavior eval / workflow eval |
| AHE-A5 | workflow overlay 和默认搜索边界更完整。 | overlay validator 要求核心 ignore/validator files；`.rgignore` 排除更多敏感本地材料。 | behavior eval / smoke |
| AHE-A6 | active task id 作为三文件 canonical，不再让 `Task ID` 混淆业务 tracker。 | active migration validator 和模板优先读取 `Active task id`。 | behavior eval / root validator |

## Clarification Check
| item | value |
|---|---|
| Requirement clarity | clear |
| Blocking questions asked | not-needed |
| Options provided | not-needed |
| Recommended defaults marked | not-needed |
| User answers captured | yes |
| Assumptions accepted | yes |
| Impact on scope / acceptance | user approved the optimization direction |

## Scope
- In scope: `/home/lsy/code/codex-workflow` starter-pack scripts, templates, references, evals, smoke, and root three files.
- Out of scope: business repositories, Codex Home, deployment targets, external model setup, plugin installation, branch/worktree creation.

## Negative Constraints
- Do not add a new agent runtime, persistent memory DB, or default multi-agent worker system.
- Do not loosen approval for write/deploy/push/DB/external-write/secrets.
- Do not make fast path / standard tasks run all validators by default.
- Do not modify business projects in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| AHE-S1 | high-permission tool registry row | `Write scope=repo-write` but `Approval=none` | router run is requested | router returns approval-required and does not execute | registry omission silently runs writer | AHE-A1 | behavior eval | command | pass |
| AHE-S2 | full hook pre-bash sensitive command | hook dispatch receives Bash command | sensitive guard evaluates it before lock contention can skip it | hardline command is blocked / warning emitted | pre-bash skipped by duplicate lock | AHE-A2 | smoke | command | pass |
| AHE-S3 | release task masks artifact gate | task plan says build dist deployment package | progress says not-needed | strict release-source validator fails | self-reported not-needed bypasses gate | AHE-A3 | behavior eval | command | pass |
| AHE-S6 | release task has generic evidence wording | task plan only says evidence method `artifact` | release-source validator runs in strict mode | validator does not require release artifact source gate | generic evidence wording creates release flow tax | AHE-A3 | Python behavior eval | command | pass |
| AHE-S4 | evidence ledger says PASS with only `command` | evidence validator runs | no replayable artifact/manual note exists | validator fails | weak command claim becomes evidence | AHE-A4 | behavior eval | command | pass |
| AHE-S5 | workflow overlay copied into business repo | overlay validator runs | required ignore/validator files are missing or local excludes incomplete | validator reports failure/warn | local workflow overlay leaks or gets deleted | AHE-A5 | behavior eval | command | pass |
| AHE-S7 | active task identity in three files | root task files contain active task fields | active migration validator runs | `Active task id` is required and `Task ID` alone is rejected | business tracker ID becomes task-state source | AHE-A6 | behavior eval + root validator | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| AHE-A1 tooling approval boundary | AHE-S1 | behavior eval | run-workflow-evals policy-approval fixture | block | `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| AHE-A2 sensitive guard paths | AHE-S2 | smoke + manual CLI | py_compile, shell syntax, strict command fixture, full smoke | block | `verify-workflow-smoke.sh`; manual CLI output |
| AHE-A3 release-source strict trigger | AHE-S3 | behavior eval | explicit dist package fixture fails strict trigger | block | Python behavior runner / `run-workflow-evals.sh` |
| AHE-A3 generic artifact false-positive guard | AHE-S6 | behavior eval | generic artifact wording and ordinary evidence zip pass as not-triggered | block | Python behavior runner / `run-workflow-evals.sh` |
| AHE-A4 evidence strength | AHE-S4 | behavior eval | weak PASS fixture rejected, including weak artifact column value | block | Python behavior runner / `run-workflow-evals.sh` |
| AHE-A5 overlay/search boundary | AHE-S5 | behavior eval + smoke | overlay fixture and ignore checks | block | Python behavior runner / smoke |
| AHE-A6 active id consistency | AHE-S7 | behavior eval + root validator | active migration fixture and root active task validator | block | Python behavior runner / root validation |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving optimization |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack files and root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Multi-Agent Role Assessment
| role | trigger | packet | verdict | main disposition |
|---|---|---|---|---|
| code-review / harness perspectives | prior review phase | chat/subagent review summaries | accepted with scoping | implemented deterministic fixes only |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance edit already had independent multi-perspective review; this implementation pass is bounded and verified by deterministic scripts.
- Fallback: local smoke / behavior eval / full profile smoke / root validators.
