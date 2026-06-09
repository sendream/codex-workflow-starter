# Task Plan

## Active Task Snapshot
- Active task id: `20260609-source-workflow-self-check`
- Current task: `20260609-source-workflow-self-check`
- User request: 给 workflow 源仓库补一个 self-check / self-overlay 轻量版本；必须区分源仓库和业务项目 overlay，不干扰正常工作流源仓库，不提交、不推送。
- Current phase: completed.

## Risk Tier
- Tier: standard
- Impact Scope: workflow-source-repo
- Reason: 新增源仓库本地验证入口和根规则说明，不改变业务项目 starter overlay 的运行语义。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| SC-A1 | 提供源仓库一键 self-check 入口。 | 新脚本能编排 contract、base smoke/eval、full 临时 apply smoke、负向 eval 和根状态检查。 | command |
| SC-A2 | 不把 full overlay 部署到源仓库根。 | 不新增根 `.agents/scripts`、`.agents/templates`、`.agents/references` 或 `.codex/hooks.json`。 | diff / status |
| SC-A3 | 不复制 validator 逻辑，避免漂移。 | self-check 只调用现有 starter scripts / validators。 | script review |
| SC-A4 | 明确边界，避免后续误用。 | 根 `AGENTS.md` 写明 self-check 不是业务项目 overlay，不启用 full hooks。 | diff |
| SC-A5 | 不提交不推送。 | 本轮只保留本地工作区变更。 | final status |

## Scope
- In scope:
  - `starter-pack/scripts/verify-workflow-self-check.sh`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - root `AGENTS.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
  - archive previous active task under `.agents/tasks/20260609-test-evidence-diversity-hardening/`
  - legacy `.agents/tasks/*` archive hygiene warnings exposed by self-check
- Out of scope:
  - Installing full profile into this repository root.
  - Creating root `.agents/scripts`, `.agents/templates`, `.agents/references`, or `.codex/hooks.json`.
  - Modifying business projects.
  - Modifying CI to call the new self-check.
  - Commit / push.

## Negative Constraints
- Do not overwrite root `AGENTS.md` with `starter-pack/project/AGENTS.md`.
- Do not enable full profile hooks in this source repository.
- Do not create a second state source such as `self_plan.md`.
- Do not add live LLM eval, network research, or business-project validation to default self-check.
- Do not commit or push this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| SC-S1 | workflow maintainer | source repo has starter-pack changes | run self-check default mode | existing starter checks and root-state checks run from one command | positive | not-needed | SC-A1 | command | self-check | pending |
| SC-S2 | workflow maintainer | full profile needs validation | self-check runs full mode | full profile is applied only to a temporary directory | boundary | no root overlay install | SC-A2 | command / diff | self-check + status | pending |
| SC-S3 | workflow maintainer | root state exists | self-check runs root-state mode | validators inspect root three files using `--root .` | regression | no duplicated validator logic | SC-A3 | command | self-check | pending |

## Example Table
| rule_id | example_id | case_type | input / state | oracle / expected observable | expected result | invalid / edge case | source | linked scenario | covered_by acceptance/risk id | must_verify |
|---|---|---|---|---|---|---|---|---|---|---|
| SC-R1 | SC-E1 | boundary | full profile validation | temporary project path only | root remains free of full overlay dirs | accidental root `.agents/scripts` install | multi-agent assessment | SC-S2 | SC-A2 | yes |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| SC-A1 self-check entry | SC-S1 | positive | command | `bash -n` and self-check selected modes pass | block | terminal output not persisted by request |
| SC-A2 no root full overlay | SC-S2 | boundary | diff/status | no root full overlay files created | block | terminal output not persisted by request |
| SC-A3 no validator duplication | SC-S3 | regression | script review | script calls existing validators | block | `starter-pack/scripts/verify-workflow-self-check.sh` |
| SC-A4 documented boundary | not-needed | not-needed | diff | root AGENTS has source self-check boundary | block | `AGENTS.md` |
| SC-A5 no commit/push | not-needed | not-needed | git status/log | no commit or push executed | block | `git log -1` remains `695c0c0` |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `starter-pack/scripts/verify-workflow-self-check.sh` | add explicit source repo self-check wrapper | existing CI commands and validators | local wrapper script | SC-A1..SC-A3 | bash/self-check | terminal output not persisted by request | yes |
| `starter-pack/scripts/verify-starter-pack-contract.sh` | require new script exists | new script | contract guards file presence | SC-A1 | contract | terminal output not persisted by request | yes |
| `AGENTS.md` | document self-check boundary | multi-agent assessment | source repo boundary rule | SC-A4 | diff | `AGENTS.md` | yes |
| root three files / archive | update active task and archive previous task | completed previous task | consistent handoff | SC-A5 | validators | terminal output not persisted by request | yes |
| legacy archives | add summary-first entries and standard filenames; mark old active progress as archived | self-check warnings | clean archive hygiene output | SC-A5 | archive validator | terminal output not persisted by request | yes |

## Evidence required before done
- [x] `bash -n starter-pack/scripts/verify-workflow-self-check.sh`
- [x] `bash starter-pack/scripts/verify-workflow-self-check.sh --base`
- [x] `bash starter-pack/scripts/verify-workflow-self-check.sh --full`
- [x] `bash starter-pack/scripts/verify-workflow-self-check.sh --root-state`
- [x] `git diff --check`
- [x] Confirm no root full overlay directories were created.
- [x] Confirm no commit/push was performed.
- [x] Legacy archive hygiene warnings resolved.

## Risks
- Self-check could become a second workflow runner if expanded beyond validation; mitigate by keeping it a thin wrapper.
- Root-state strict checks may fail during in-progress tasks before evidence exists; mitigate by running before handoff/commit, not every prompt.

## Open questions
- Whether to later replace CI inline steps with this wrapper after it proves stable. Out of scope for this task.
