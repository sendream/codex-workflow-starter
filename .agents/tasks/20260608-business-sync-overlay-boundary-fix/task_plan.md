# Task Plan

## Active Task Snapshot
- Active task id: `20260608-business-sync-overlay-boundary-fix`
- Current task: `20260608-business-sync-overlay-boundary-fix`
- User request: 同步最新 workflow 到所有已知业务项目，并用多 agent 审查同步结果。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: multi-project-local-overlay
- Reason: 同步 workflow overlay 到多个业务项目，涉及本地项目边界、ignore 规则、hooks、三文件 validator 和多 agent 审查收口。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| BSF-A1 | 将最新 full workflow overlay 同步到所有已知业务项目。 | 7 个项目 apply 成功，workflow smoke 通过。 | sync log / smoke log |
| BSF-A2 | 使用多 agent 独立审查同步结果。 | 至少 3 个只读视角分别审查同步完整性、active task 迁移、overlay/业务污染。 | multi-agent review summary |
| BSF-A3 | 修复审查发现的同步污染。 | 不再覆盖业务项目既有 `.gitignore`；workflow excludes 写入 `.git/info/exclude`；Git 项目 overlay boundary 通过。 | script diff / project checks |
| BSF-A4 | 保留业务项目长期知识和业务源码边界。 | 不使用 `--overwrite-references`；不修改业务源码；不 staging 业务/overlay 文件。 | git status / validator |
| BSF-A5 | 同步修复回 starter-pack。 | apply 脚本、overlay validator、smoke/eval/README/contract 更新并通过验证。 | base/full smoke / eval / contract |

## Scope
- In scope:
  - `starter-pack/scripts/apply-starter-pack.sh`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - `starter-pack/README.md`
  - `starter-pack/project/.gitignore`
  - `starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - Known business project workflow overlay sync:
    - `/mnt/c/users/admin/desktop/kaifa/kxslpt/kxslyy`
    - `/home/lsy/fish_asr`
    - `/home/lsy/taobao`
    - `/home/lsy/quant`
    - `/home/lsy/intelligent_customer`
    - `/home/lsy/kxxwpt`
    - `/home/lsy/screen`
  - root three files
- Out of scope:
  - Business source implementation.
  - Business project commit / push.
  - Business active task migration repair.
  - Codex Home changes.
  - External model reviewer startup.

## Negative Constraints
- Do not use `--overwrite-references`.
- Do not overwrite existing business project `.gitignore` by default.
- Do not run `git add -A` or stage business project changes.
- Do not claim business active tasks were migrated unless the active migration validator passes.
- Do not treat non-git project roots as clean Git worktrees.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| BSF-S1 | workflow maintainer | 7 known business projects exist | sync full profile | every project reports apply success and smoke pass | missing project / smoke failure | BSF-A1 | command | sync/smoke log | pass |
| BSF-S2 | reviewer coordinator | user explicitly requests multi agent review | spawn read-only reviewers | independent findings returned for sync completeness, migration risk, overlay pollution | reviewer modifies files | BSF-A2 | agent review | final messages | pass |
| BSF-S3 | business repo maintainer | existing tracked `.gitignore` contains project rules | sync workflow with `--overwrite` | `.gitignore` is not modified; local workflow excludes are in `.git/info/exclude` | starter template replaces project ignore rules | BSF-A3, BSF-A4 | command | git diff / overlay validator | pass |
| BSF-S4 | overlay gate | `.graphifyignore` is part of local workflow overlay | validate boundary | validator requires local exclude coverage for `.graphifyignore` | graphify ignore can be staged accidentally | BSF-A3, BSF-A5 | smoke/eval | command | pass |
| BSF-S5 | workflow repo maintainer | apply and validator scripts changed | run repository validation | behavior eval, workflow eval, base/full smoke, starter contract pass | template-only confidence | BSF-A5 | command | validation log | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| BSF-A1 sync all projects | BSF-S1 | command | apply all projects; run business smoke all projects | block | `/tmp/codex-workflow-sync-20260608.log`, `/tmp/codex-workflow-smoke-business-final-20260608.log` |
| BSF-A2 multi-agent review | BSF-S2 | review output | 3 reviewers complete with dispositions | block | thread subagent results |
| BSF-A3 `.gitignore` protection | BSF-S3 | command | restore business `.gitignore`; reapply; git diff `.gitignore` = 0; overlay validator pass | block | `/tmp/codex-workflow-git-overlay-final-20260608.log` |
| BSF-A4 project boundary | BSF-S3 | command | staged diff = 0 for Git projects; references protected by apply default | block | git staged checks, apply logs |
| BSF-A5 starter validation | BSF-S4, BSF-S5 | command | python/shell syntax, behavior eval, workflow eval, base smoke, full smoke, starter contract | block | validation logs |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user explicitly requested sync to business projects and multi-agent review |
| Allowed write scope | workflow overlay sync in listed business project roots; starter-pack sync-safety fix in `/home/lsy/code/codex-workflow` |
| Prohibited actions | business source changes / business commit or push / Codex Home write / overwrite references / external reviewer |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Authorization scope | not-needed |
| Start required | no |
| Start result | not-needed |
| Reason | user explicitly requested multi-agent review, but not as formal Policy-Auto role-review packet gate; results are recorded in progress under Multi-Agent Sync Review |
| Fallback | deterministic sync logs, business smoke, overlay boundary validators, root starter-pack validation |
