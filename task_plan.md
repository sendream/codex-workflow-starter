# Task Plan

## Task
优化工作流对“已验证失败路径”和“已知坏环境债务”的沉淀和复用，避免新会话在 WSL / Windows、构建、部署、浏览器或外部命令场景中重复先走已知坏路径，或在已有稳定替代方案时顺手修坏环境。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-11

## Risk Tier
- Tier：standard
- Impact Scope：cross-package
- 理由：修改 starter-pack 核心路由、skill、模板、eval、README、总方案文档，并补充真实业务项目 `kxslyy` 的长期知识；不改业务源码、不提交业务产物、不新增依赖。

## Requirement Contract
- 需求来源：用户指出 `kxslyy` 复杂任务中反复重试 WSL 等已知坏路径，要求开始优化。
- 目标：
  - 将 `kxslyy` 已反复验证的环境 / 构建 / SSH / HTTP / 浏览器 / 数据库坑沉淀到 `.agents/references/`。
  - 在 starter-pack 中增加 Known-Bad Path Guard：执行前先查项目约定和常见坑，收口时强制处理失败路径是否提升。
  - 增加 Environment Debt Gate：已知坏环境有稳定替代方案时，交付阶段走稳定路径并记录债务；没有稳定替代方案时升级为 blocker。
  - 更新 README、总方案文档和 eval 覆盖。
- 非目标：
  - 不做 hook 自动路径改写。
  - 不新增 wrapper 命令或依赖。
  - 不改 `kxslyy` 业务源码。
  - 本轮不提交 / 推送，除非用户后续要求。

## Design Checkpoint
- Brainstorming：light，已先与 Gemini 独立评审并形成最终判断。
- Decision：采用轻量门禁 + references 沉淀，不做自动化路径劫持。
- Trade-offs：增加少量文档和 smoke 断言，换取新会话更稳定；避免 wrapper/hook 自动改写带来的隐式行为。

## Scope
本次会改：
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/references/project-conventions.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/references/common-pitfalls.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/references/browser-regression.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/AGENTS.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/code_review.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/skills/*`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/templates/*`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/evals/case-34-known-bad-path-knowledge.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/scripts/run-workflow-evals.sh`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/references/common-pitfalls.md`
- `starter-pack/project/.agents/templates/findings.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/evals/case-34-known-bad-path-knowledge.md`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

## Negative Constraints
- 不自动修改 hooks 行为来拦截或改写命令。
- 不把 `progress.md` / `findings.md` 当成长期知识唯一入口。
- 不把业务项目的临时证据、密钥、运行态产物或部署包纳入提交。
- 不把所有任务都强制读取长上下文；Known-Bad Path Guard 只在环境、构建、测试、部署、SSH、浏览器、外部命令或重复失败场景触发。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `kxslyy/.agents/references/*` | 补项目知识 | `findings.md` / `progress.md` 历史证据 | 真实稳定路径和坑点 | 新会话可直接查到 WSL/Windows、Maven、pnpm、SSH、HTTP、浏览器、DB 坑 | review | pass | yes |
| `kxslyy` workflow files | 同步强路由和门禁 | starter 规则 + 项目坑 | WSL OpenSSH 环境债务、Windows OpenSSH 稳定路径 | kxslyy smoke/eval 通过 | smoke/eval | pass | yes |
| starter routing / skills | 增加 Known-Bad Path Guard + Environment Debt Gate | 用户痛点和评审结论 | 执行前查坑、收口时沉淀，交付中不顺手修已知坏环境 | smoke 能检查关键短语 | smoke | pass | yes |
| templates / eval | 增加记录位和 case-34 | 失败路径和环境债务规则 | `Known-Bad Path Promotion` + `Environment Debt` + eval | eval runner 要求 case-34 | eval | pass | yes |
| README / 总方案 | 同步说明 | starter 行为变化 | 接入说明更新 | 文档与 smoke/eval 一致 | diff/smoke | pass | yes |
| eval runner | 消除并发污染 | 并行 smoke/eval 暴露固定 `/tmp` JSON 竞态 | behavior eval 输出写入本轮 `mktemp` 目录 | 并行/单独 eval 不互相覆盖 | eval | pass | yes |

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| shell syntax | command | `sh -n` for modified shell scripts | none | none | block | pass |
| local skill syntax | command | `validate-local-skills.py` | none | none | block | pass |
| base smoke | command | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| workflow eval | command | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | none | none | block | pass |
| eval negative | command | 临时移除 case-34 后运行 eval，应失败 | none | none | block | pass |
| starter contract | command | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | none | none | block | pass |
| full profile smoke | command | git 临时目录 apply `--profile full --merge-hooks` 后运行 smoke | none | none | block | pass |
| kxslyy smoke | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | warn | pass |
| kxslyy eval | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && sh .agents/scripts/run-workflow-evals.sh` | none | none | warn | pass |
| diff hygiene | command | `git diff --check` | none | none | warn | pass |

## Acceptance Criteria
- [x] `kxslyy` 长期知识记录已知坏路径和稳定路径。
- [x] starter-pack 路由和 skill 明确 Known-Bad Path Guard。
- [x] starter-pack 和 `kxslyy` 明确 Environment Debt Gate。
- [x] 三文件模板支持 known-bad path promotion 和 environment debt。
- [x] eval case 和 smoke 覆盖新增规则。
- [x] README 和总方案文档同步。
- [x] 验证命令通过，或明确未验证风险。

## Open Questions
- 无阻塞问题。

## Failed Attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-11 | `validate-local-skills.py --root starter-pack/project` | 脚本不支持 `--root` 参数 | 改用位置参数 `validate-local-skills.py starter-pack/project`，通过 |
| 2026-05-11 | full profile smoke 在非 git 临时目录运行 | full hooks stable root 检查失败 | 改用 `git init` 后的临时项目重跑，通过 |
| 2026-05-11 | 并行运行 kxslyy smoke 和 eval | eval 读取固定 `/tmp/workflow-behavior-*.json` 时出现空 JSON | 改为写入本轮 `mktemp` 目录，单独重跑 kxslyy eval 通过 |

## Follow-up Plan: Patch-Risk Gates
- 时间：2026-05-13
- 需求来源：用户要求基于 `kxslyy` 复杂任务复盘，设计并实施“局部打补丁倾向”修复方案；用户选择只改通用模板。
- 范围：仅修改 `starter-pack/project` 和 full profile smoke，不同步业务项目、不引入 Memory、不新增 hook 自动拦截。
- 目标：
  - 在项目模板中加入 Pattern Escalation Gate，防止同构模块逐点补洞。
  - 在项目模板中加入 Dependency / Browser Patch Gate，约束第三方 UI / DOM / 浏览器自动化补丁。
  - 细化 Known-Bad Path / Environment Debt 在 release / deploy 语境下的阻断和 Intent Declaration。
- 验收：
  - base smoke 通过。
  - full profile 临时应用后 smoke 通过。
  - 修改过的 shell 脚本 `bash -n` / `sh -n` 通过。
  - `git diff --check` 通过。

## Follow-up Plan: External Tool Boundary P1
- 时间：2026-05-13
- 需求来源：用户要求完成上一轮最终优先级中的 P1。
- 范围：只改 `codex-workflow` starter 模板、自测和说明；不改业务项目、不新增外部依赖、不做 live LLM eval。
- 目标：
  - 给 workflow behavior eval 增加 `repo-write` / `external-write` 未授权不执行的确定性合约。
  - 保持外部 skill no-bypass 的测试边界在 tooling-router / approval / evidence 层，不测试模型隐式调用。
  - 同步 README、总方案和相关 eval case 描述。
- 验收：
  - `run-workflow-evals.sh` 正向通过，并能看到 external write-scope approval boundary 行为用例。
  - 临时破坏 required eval case 后负向失败。
  - base smoke 和 full profile 临时安装后 smoke 通过。

## Follow-up Plan: Isolated Reviewer Enhanced Review
- 时间：2026-05-13
- 需求来源：用户同意第三方专家和 Gemini 复评结论，要求开始设计优化方案并实施。
- 范围：修改 `codex-workflow` starter、模板、eval、README、总方案，并同步到 `kxslyy` workflow 文件；不改业务源码、不引入 live LLM CI、不新增默认外部 reviewer。
- 目标：
  - 把 isolated reviewer 固化为 `enhanced-review` 的条件增强项。
  - 明确 `high / release` 必须评估，不等于必须启动。
  - 增加 review packet、脱敏、只读权限、evidence level、预算和 fallback 规则。
  - 增加确定性 eval，防止规则滑坡成所有代码改动默认 reviewer。
- 验收：
  - starter base smoke 通过。
  - workflow eval 通过并强制包含 case-35。
  - full profile 临时应用后 smoke 通过。
  - kxslyy 同步后 smoke/eval 通过。
  - `git diff --check` 通过。

## Follow-up Plan: Local Skill Promotion Gate
- 时间：2026-05-13
- 需求来源：用户同意第三方专家补充建议，要求按方案实施“本地 skill 沉淀是评估门，不是自动创建机制”。
- 范围：修改 `codex-workflow` starter 模板、eval、smoke、README、总方案，并同步到 `kxslyy` workflow 文件；不创建新的业务 skill、不安装全局 skill、不改业务源码。
- 目标：
  - 明确 `recommend-create` / `recommend-promote` 只是建议，不是授权。
  - 增加 Local Skill Candidate Log 和 progress 收口评估。
  - 规定项目事实先更新 `.agents/references/`，再更新 skill 引用或 SOP。
  - 增加 De-projectization Check，防止项目专属 skill 直接晋升 starter-pack / global。
  - 增加确定性 eval 和 smoke 断言，防止规则滑坡成自动创建 / 自动升级。
- 验收：
  - starter base smoke 通过。
  - workflow eval 通过并强制包含 case-36。
  - 临时移除 case-36 后 eval 预期失败。
  - full profile 临时应用后 smoke 通过。
  - kxslyy 同步后 smoke/eval 通过。
  - `git diff --check` 通过。

## Follow-up Plan: Release Artifact Source Gate P0/P1
- 时间：2026-05-14
- 需求来源：用户要求根据第三方专家、Gemini Pro 和 Codex 复评意见，把 P0 / P1 优化一起做完。
- 范围：只修改 `codex-workflow` starter 模板、eval、smoke、README、总方案和根三文件；不自动同步业务项目、不新增 hook 自动拦截、不引入 live LLM CI。
- 目标：
  - 新增 P0 `Release Artifact Source Gate`：release / external-system 构建 jar / dist / container / 部署包时，记录产物来源证据。
  - 允许三种来源模式：`clean-source-build`、`source-manifest-build`、`allowed-diff-build`。
  - dirty worktree 构建发布产物时，证据写入 `.agent-state/runs/<run_id>/release-source/`，并记录 artifact sha256、allowed source scope 和无关 dirty source 处理。
  - 强化 P1：release/external-system 必须显式记录 isolated reviewer assessment；跨层字段契约 / 空值语义 Design Gate 默认 `light`；full regression 既有漂移触发 Pattern Escalation；empty business value vs DB `NOT NULL` 进入长期知识模板。
- 非目标：
  - 不强制 `git stash`、`git reset`、清空工作区。
  - 不让所有任务触发 Release Artifact Source Gate。
  - 不把 `git worktree` 设为默认，只作为可选强审计路径。
  - 不让 reviewer 成为默认 gate 或第二事实源。
- 验收：
  - starter base smoke 通过。
  - workflow eval 通过并强制包含 case-37。
  - 临时移除 case-37 后 eval 预期失败。
  - 临时移除 progress 模板中的 `Release Artifact Source Gate` 后 smoke 预期失败。
  - full profile 临时应用后 smoke 通过。
  - `validate-local-skills.py`、starter contract 和 `git diff --check` 通过。
