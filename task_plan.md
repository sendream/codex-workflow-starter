# Task Plan

## Task
修复本仓库无法推送到远端 `main` 的问题，并安全合并本地与远端已分叉提交。

## Current phase
- 阶段：验证中
- 最近计划同步时间：2026-04-27

## Goal
- [x] 确认 `git push origin main` 被拒绝的真实原因
- [x] 修复当前仓库到 GitHub 的不稳定传输入口
- [x] fetch 远端真实 `main`
- [x] 合并远端 `main` 与本地 `main`
- [x] 完成 smoke/eval 验证
- [ ] 正常推送合并后的 `main`

## Traceability
- Requirement ID：workflow-git-main-push-fix
- Feature ID：workflow-repository-maintenance
- Issue ID：optional
- PR ID：optional
- Release note：not-needed

## Risk Tier
- Tier：high
- 理由：涉及远端 `main` 分叉合并和 starter-pack 主流程文件冲突，不能覆盖远端未知提交。
- 流程强度：full complex path

## Requirement Contract
- 需求来源：用户要求“查一下为什么推送不到main，并修复这个问题”。
- 目标：在不 force push、不破坏远端历史的前提下，让本地 `main` 与远端 `main` 合并并可正常推送。
- 非目标：不重写远端历史；不改全局 SSH 配置；不改业务项目或 Codex Home。
- 验收标准：fetch/push 走稳定入口；merge 冲突解决；关键 smoke/eval 通过；`origin/main` 指向合并后的提交。
- 变更边界：本仓库 Git 本地配置、merge commit、根三文件。

## Design Checkpoint
- Brainstorming：not-needed
- Options：
  1. force push：最快但会覆盖远端未知提交，拒绝采用。
  2. fetch 远端后合并再推送：保留双方历史，采用。
  3. 只推 feature branch：不能修复 `main` 分叉问题，不采用。
- Decision：使用稳定 SOCKS5 SSH 入口 fetch 远端 `main`，合并冲突后正常 push。
- Trade-offs：需要处理冲突，但保留远端历史，风险最低。
- User approval：inherited

## Scope
本次会改：
- 本仓库 `.git/config` 的 `core.sshCommand`
- merge 冲突文件
- 根目录 `task_plan.md`、`findings.md`、`progress.md`

本次不改：
- 不改全局 `~/.ssh/config`
- 不改业务项目
- 不改 Codex Home
- 不使用 force push

## Architecture Impact
- Impact：none
- 影响边界：Git 同步与工作流文档合并，不改变 starter-pack 架构决策。
- 决策：not-needed
- 是否更新 `architecture-notes.md`：not-needed

## Minimal file set
当前阶段最小相关文件集合：
- `.git/config`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/skills/*/SKILL.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/references/tooling-map.md`
- 根目录三文件

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、systematic-debugging、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：not-needed
- Tooling router：not-needed

## Assumptions
- 远端 `main` 的提交必须保留。
- `127.0.0.1:7897` 当前是可用 SOCKS5 代理入口。
- 本次冲突以“保留双方非冲突改动，冲突块保留本地后续轻量治理增强”为原则。

## Constraints
- 不 force push。
- 不覆盖远端历史。
- 不扩大到业务项目或 Codex Home。
- 保持 UTF-8（无 BOM）。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| Git 入口修复 | `git ls-remote`、`git fetch`、`git push` | none | 检查 remote head | block |
| merge 冲突解决 | `rg` 确认无冲突标记、脚本语法、base/full smoke、eval、contract | none | diff review | block |
| 根三文件 | 内容一致性检查 | none | 状态与实际进度一致 | warn |

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| `.git/config` | 设置仓库级 SSH SOCKS5 ProxyCommand，清理临时 remote section | `git ls-remote` 成功 | done |
| merge 冲突文件 | 保留远端非冲突改动，冲突块保留本地后续治理增强 | smoke/eval/contract passed | done |
| 根三文件 | 更新为当前 main 推送修复任务 | 人工检查 | done |
| `main` | 合并后正常 push | 待执行 | pending |

## Acceptance criteria
- [x] 本地无未解决 merge 冲突
- [x] 关键 workflow 验证通过
- [ ] `git push origin main` 成功
- [ ] `origin/main` 指向合并提交

## Evidence required before done
- [x] `rg -n '^(<<<<<<<|=======|>>>>>>>)'` 无输出
- [x] `bash -n` / `sh -n` / Python syntax 通过
- [x] base smoke 通过
- [x] full profile smoke 通过
- [x] eval 通过
- [x] starter contract 通过
- [ ] `git push origin main` 成功

## Risks
- 风险 1：远端 `tooling router` 与本地后续轻量治理改动在同文件交叉，冲突解决可能漏掉合同断言；通过 smoke/eval/contract 验证。
- 风险 2：当前 SOCKS5 代理入口依赖本机环境；本次只写入仓库级 Git 配置，不扩大到全局。

## Open questions
- 无。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-27 | 直接 `git push origin main` | rejected: fetch first | 先 fetch/merge 远端 main |
| 2026-04-27 | 默认 SSH / 443 fetch | pack 阶段超时或断开 | 改用 SOCKS5 ProxyCommand |
