# Progress

## Status
- 当前阶段：completed
- 更新时间：2026-05-11 09:20 CST
- 结论：Known-Bad Path Guard + Environment Debt Gate 已落地，项目知识、starter-pack、README、总方案和 kxslyy workflow 已更新；验证通过。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | 读取 `writing-skills`、`test-driven-development`、`verification-before-completion` |
| brainstorming | light | 已先完成 Codex/Gemini 独立评审和最终方案 |
| risk_tier | standard | 修改 workflow 模板、skills、eval 和真实项目 references |
| impact_scope | cross-package | workflow repo + `kxslyy` references；不改业务源码 |
| read_before_decide | done | 已读取 `kxslyy` 三文件、references、starter-pack routing、skills、smoke、eval |
| project_context | done | 真实项目知识缺口确认：占位 references 未吸收三文件经验 |
| push_gate | not-requested | 本轮用户未要求 commit / push |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| kxslyy references | `project-conventions.md`, `common-pitfalls.md`, `browser-regression.md` | modified | 只改项目知识，不改业务源码 |
| kxslyy workflow files | `AGENTS.md`, `code_review.md`, `.agents/skills/*`, `.agents/templates/*`, `.agents/evals/case-34...`, `.agents/scripts/run-workflow-evals.sh`, `.agents/scripts/verify-workflow-smoke.sh` | modified | 同步强路由、Environment Debt Gate 和 WSL OpenSSH 环境债务 |
| workflow routing / skills | `AGENTS.md`, `project-context`, `ship-check`, `workflow-details`, `code_review.md` | modified | 增加 Known-Bad Path Guard + Environment Debt Gate |
| templates / eval | `findings.md`, `progress.md`, `case-34`, `run-workflow-evals.sh`, `verify-workflow-smoke.sh` | modified | 增加 known-bad path / environment debt 记录和回归覆盖；eval 临时输出改为 mktemp |
| docs | `starter-pack/README.md`, `codex_multi_project_final_total_v5.md` | modified | 同步接入说明和总方案 |
| workflow-state | `task_plan.md`, `findings.md`, `progress.md` | modified | 当前任务状态同步 |

## Validation
| check | result | evidence | conclusion |
|---|---|---|---|
| shell syntax | pass | `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`; `sh -n .agents/scripts/run-workflow-evals.sh && bash -n .agents/scripts/verify-workflow-smoke.sh` in kxslyy | 通过 |
| local skill validation | pass | `python3 starter-pack/project/.agents/scripts/validate-local-skills.py starter-pack/project` | 4 个 repo-local skills 通过 |
| base smoke | pass | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | 通过，含 Known-Bad Path Guard 断言 |
| workflow eval | pass | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | 29 个 eval case 通过，含 case-34 |
| eval negative | pass | 临时移除 `case-34-known-bad-path-knowledge.md` 后运行 eval | 预期失败：missing required eval case |
| starter contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | 通过 |
| full profile smoke | pass | git 临时目录 apply full profile 后运行 smoke | 通过 |
| kxslyy workflow smoke | pass | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && bash .agents/scripts/verify-workflow-smoke.sh` | 通过；已包含 WSL OpenSSH 环境债务断言 |
| kxslyy workflow eval | pass | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && sh .agents/scripts/run-workflow-evals.sh` | 34 个 eval case 通过，含 case-34 |
| diff whitespace | pass | `git diff --check` | 通过 |
| kxslyy diff whitespace | pass | `git diff --check -- <workflow files>` | 通过 |

## Final Evidence Ledger
| acceptance id | matrix status | supplemental evidence | final status | notes |
|---|---|---|---|---|
| A1 kxslyy knowledge | PASS | references diff + kxslyy smoke | PASS | 已补环境、构建、SSH、HTTP、浏览器、DB 坑 |
| A2 starter guard | PASS | base smoke + full smoke | PASS | AGENTS/project-context/workflow-details/ship-check 已覆盖 Known-Bad Path 和 Environment Debt |
| A3 eval coverage | PASS | workflow eval + negative eval | PASS | case-34 被 runner 强制要求 |
| A4 docs consistency | PASS | README / 总方案 diff + smoke | PASS | 接入说明同步 |
| A5 kxslyy sync | PASS | kxslyy smoke/eval | PASS | WSL OpenSSH 环境债务与 Windows OpenSSH 稳定路径已进入强路由和项目知识 |

## Failure Loop Guard
| issue | strikes | last evidence | next action | known-bad path status | environment debt status |
|---|---:|---|---|---|---|
| fixed `/tmp` eval JSON 并发覆盖 | 1 | kxslyy smoke/eval 并行时 JSONDecodeError | fixed | promote-needed | not-needed |

## Environment Debt Status
| bad environment / path | stable workaround | current policy | repair trigger | owner / follow-up | status |
|---|---|---|---|---|---|
| `kxslyy` WSL OpenSSH 卡住 | Windows OpenSSH / PowerShell 参数数组 | 交付阶段默认走 Windows 侧 | 用户要求环境修复 / Windows OpenSSH 失效 / 验证 WSL OpenSSH 已修复 | project owner | recorded |

## Knowledge Promotion
| target | status | notes |
|---|---|---|
| `kxslyy/.agents/references/*` | updated | 已沉淀稳定路径和项目坑 |
| starter-pack | updated | 已增加 guard、模板、eval，并完成验证 |
| README / 总方案 | updated | 已同步说明并完成验证 |
| eval runner temp output | updated | 固定 `/tmp` 改为 `mktemp` 目录，避免并发污染 |

## Red-Team Review
- 当前结论：未发现阻断项。
- 已守住边界：未改 hooks 自动行为；未新增依赖；未改业务源码；未提交运行态产物。
- 注意：`kxslyy` 的 workflow 文件在该业务仓库中目前是未跟踪文件状态，属于 workflow 未提交状态的一部分；本轮未做业务仓库 commit。

## Next Action
- 等待用户决定是否 commit / push workflow 仓库和业务项目 workflow 文件。

## Handoff
- 当前阶段：completed。
- 下一步：如需交付到远端，执行 Push Gate 后 commit / push。

## Follow-up Progress: Patch-Risk Gates
- 时间：2026-05-13
- 状态：completed
- 用户选择：只改模板，不同步业务项目。
- 已完成：
  - `starter-pack/project/AGENTS.md` 增加 Pattern Escalation Gate、Dependency / Browser Patch Gate 路由和 guardrail。
  - `starter-pack/project/.agents/references/workflow-details.md` 增加 Pattern Escalation、Dependency / Browser Patch 细则，并细化 Known-Bad Path / Environment Debt。
  - `starter-pack/project/.agents/references/common-pitfalls.md` 增加同构局部补洞和过早依赖补丁两个通用坑位。
  - `starter-pack/project/.agents/references/project-conventions.md` 增加 known-bad path、environment debt、pattern escalation、dependency/browser patch 的项目占位要求。
  - base / full profile smoke 增加关键短语断言。
- 未做：
  - 未修改业务项目。
  - 未新增 Memory、外部工具或 hook 自动拦截。
- 下一步：
  - 等待用户决定是否 commit / push。
- 验证：
  - `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `git diff --check` 通过。
  - `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - 临时 git 目录执行 `apply-starter-pack.sh --project-dir <tmp> --profile full --merge-hooks` 后运行 full smoke 通过。
- Failed attempt:
  - `apply-starter-pack.sh --profile full --target <tmp> --merge-hooks` 失败；脚本当前参数名是 `--project-dir`，已按 usage 重跑通过。

## Follow-up Progress: External Tool Boundary P1
- 时间：2026-05-13
- 状态：completed
- 已完成：
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh` 增加 `external write-scope approval boundary` 行为用例。
  - `case-27-external-skill-intake.md` 和 `case-29-workflow-behavior-evals.md` 增加 repo-write / external-write 未授权不执行的 pass criteria。
  - `workflow-details.md`、`starter-pack/README.md`、`codex_multi_project_final_total_v5.md` 同步 behavior eval 覆盖范围。
  - base / full profile smoke 增加关键短语断言。
- 验证：
  - `grep -q 'external write-scope approval boundary' starter-pack/project/.agents/scripts/run-workflow-evals.sh` 修改前返回 1，作为红灯确认。
  - `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` 通过，并包含 `behavior eval: external write-scope approval boundary blocks execution`。
  - `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - 临时移除 `case-27-external-skill-intake.md` 后运行 eval，按预期失败 `Workflow evals failed: 1 failure(s)`。
  - 临时目录执行 `apply-starter-pack.sh --project-dir <tmp> --profile full --merge-hooks` 后运行 smoke 通过。
  - `bash starter-pack/scripts/verify-starter-pack-contract.sh` 通过。
  - `git diff --check` 通过。
- 未做：
  - 未同步业务项目。
  - 未把 behavior eval 重构为 YAML/Python runner。
  - 未新增外部工具或 live LLM eval。

## Follow-up Progress: Isolated Reviewer Enhanced Review
- 时间：2026-05-13
- 状态：completed
- 已完成：
  - `starter-pack/project/code_review.md` 增加 isolated reviewer 条件增强规则。
  - `starter-pack/project/.agents/references/workflow-details.md` 增加 External / Isolated Agent Review 细则。
  - `starter-pack/project/.agents/templates/progress.md` 增加 `isolated_reviewer` trace 和 `Isolated Reviewer` 记录块。
  - 新增 `case-35-isolated-reviewer.md`，并加入 eval required cases。
  - `verify-workflow-smoke.sh` 增加 isolated reviewer 关键短语断言。
  - `starter-pack/README.md` 和 `codex_multi_project_final_total_v5.md` 已同步说明。
- 同步：
  - 已增量同步到 `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy` 的 workflow 文件。
  - 未覆盖业务源码；`kxslyy` workflow 文件在该业务仓库内仍是未跟踪文件状态。
- 验证：
  - `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` 通过。
  - 临时移除 `case-35-isolated-reviewer.md` 后运行 eval，按预期失败 `missing required eval case`。
  - 临时目录执行 `apply-starter-pack.sh --project-dir <tmp> --profile full --merge-hooks` 后运行 smoke 通过。
  - `bash starter-pack/scripts/verify-starter-pack-contract.sh` 通过。
  - `git diff --check` 通过。
  - `kxslyy`: `sh -n .agents/scripts/run-workflow-evals.sh && bash -n .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `kxslyy`: `bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `kxslyy`: `sh .agents/scripts/run-workflow-evals.sh` 通过。
- 剩余风险：
  - `kxslyy` 当前存在大量既有业务修改和 runtime data tracked dirty，本轮只同步 workflow，不处理这些业务改动。

## Follow-up Progress: Local Skill Promotion Gate
- 时间：2026-05-13
- 状态：completed
- 已完成：
  - `starter-pack/project/.agents/references/workflow-details.md` 增加 Local Skill Promotion / Update Assessment。
  - `starter-pack/project/.agents/templates/findings.md` 增加 `Local Skill Candidate Log`。
  - `starter-pack/project/.agents/templates/progress.md` 增加本地 skill 收口评估块。
  - `case-21-skill-authoring.md` 补“不得自动创建 / 自动更新 / 自动全局化”边界。
  - 新增 `case-36-local-skill-promotion.md`，并加入 eval required cases。
  - `verify-workflow-smoke.sh` 增加 case-36、recommend-create 非授权、references 事实源、De-projectization Check、候选日志非 tracker 等断言。
  - full profile smoke 同步增加 case-36 和本地 skill promotion 关键断言，避免 full 覆盖 base 检查。
  - `starter-pack/README.md` 和 `codex_multi_project_final_total_v5.md` 已同步说明。
- 验证：
  - `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` 通过。
  - `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` 通过，31 个 eval case，含 case-36。
  - `python3 starter-pack/project/.agents/scripts/validate-local-skills.py starter-pack/project` 通过。
  - `bash starter-pack/scripts/verify-starter-pack-contract.sh` 通过。
  - 临时移除 `case-36-local-skill-promotion.md` 后运行 eval，按预期失败 `Workflow evals failed: 1 failure(s)`。
  - 临时目录执行 `apply-starter-pack.sh --project-dir <tmp> --profile full --merge-hooks` 后运行 smoke 通过。
  - `git diff --check` 通过。
  - `kxslyy`: `sh -n .agents/scripts/run-workflow-evals.sh && bash -n .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `kxslyy`: `python3 .agents/scripts/validate-local-skills.py .` 通过。
  - `kxslyy`: `bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `kxslyy`: `sh .agents/scripts/run-workflow-evals.sh` 通过，36 个 eval case，含 case-36。
  - `kxslyy`: workflow 文件 trailing whitespace 检查通过（这些文件在业务仓库内多为 untracked，未用 `git diff --check` 代表完整检查）。
- 同步：
  - 已增量同步到 `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy` 的 workflow 文件。
  - 未覆盖业务源码；`kxslyy` workflow 文件在该业务仓库内仍是未跟踪文件状态。
- Local Skill Promotion / Update Assessment：
  - Decision：none。
  - Skill：not-needed。
  - Reason：本轮改的是 workflow gate 和模板，不创建项目专项 skill。
  - Evidence：base smoke / eval / negative eval / full smoke。
  - Next action：等待用户决定是否 commit / push。
- 剩余风险：
  - `kxslyy` 当前存在大量既有业务修改和 runtime data tracked dirty，本轮只同步 workflow，不处理这些业务改动。

## Follow-up Progress: Release Artifact Source Gate P0/P1
- 时间：2026-05-14
- 状态：completed
- 已完成：
  - `workflow-details.md` 增加 Release Artifact Source Gate，并补 Design Gate 字段契约、Pattern Escalation full regression 漂移规则。
  - `progress.md` 模板增加 `release_artifact_source_gate` trace、`Release Artifact Source Gate` 记录块和 `Pattern Escalation` 记录块。
  - `task_plan.md` 模板增加 release artifact source 验收检查项。
  - `ship-check` 和 `code_review.md` 增加 release artifact source 检查。
  - `project-conventions.md` / `common-pitfalls.md` 增加 field contract / nullability 与 empty business value vs DB `NOT NULL` 模板知识。
  - 新增 `case-37-release-artifact-source-gate.md`，并加入 eval runner 和 base/full smoke 断言。
  - `starter-pack/README.md` 和 `codex_multi_project_final_total_v5.md` 已同步说明。
- 验证：
  - `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` 通过。
  - `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` 通过。
  - `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` 通过，32 个 eval case，含 case-37。
  - `python3 starter-pack/project/.agents/scripts/validate-local-skills.py starter-pack/project` 通过。
  - `bash starter-pack/scripts/verify-starter-pack-contract.sh` 通过。
  - 临时移除 `case-37-release-artifact-source-gate.md` 后运行 eval，按预期失败 `Workflow evals failed: 1 failure(s)`。
  - 临时移除 progress 模板中的 release-source packet 路径后运行 smoke，按预期失败 `progress template records release-source packet`。
  - 临时目录执行 `apply-starter-pack.sh --project-dir <tmp> --profile full --merge-hooks` 后运行 full smoke 通过。
  - `git diff --check` 通过。
- Local Skill Promotion / Update Assessment：
  - Decision：none。
  - Skill：not-needed。
  - Reason：本轮改的是 workflow gate 和模板，不创建项目专项 skill。
  - Evidence：base smoke / eval / negative eval / full smoke / starter contract。
  - Next action：如用户要求，提交并推送；业务项目同步需单独授权。
