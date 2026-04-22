# Task Plan

## Task
按两批评估结论优化 starter 工作流：增加 hooks-only manifest/render/merge、bootstrap validate、CI 合同测试和可选交付元数据字段。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-22

## Goal
- [x] 新增 `workflow.manifest.yaml`，只承载 hooks/profile/root strategy 的 MVP，不迁移全部目录结构
- [x] 新增 `render-hooks.py` / `merge-hooks.py`，支持 `git-root` 与 `workspace-absolute`
- [x] 让 `apply-starter-pack.sh` 保持 legacy copy 默认行为，并提供显式 `--merge-hooks` 路径
- [x] 新增 `validate-bootstrap.sh`，默认 warning-only，`--strict` 才阻断
- [x] 给模板和 `ship-check` 增加可选 `Requirement ID` / `Feature ID` / `Issue ID` / `PR ID` / `Release note`
- [x] 增加 GitHub Actions CI 合同测试
- [x] 跑通 base/full/smoke/eval/negative/脚本语法验证

## Scope
本次会改：
- `starter-pack/workflow.manifest.yaml`
- `starter-pack/scripts/`
- `starter-pack/project/.agents/scripts/`
- `starter-pack/project/.agents/templates/`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/references/`
- `starter-pack/project/.agents/evals/`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `.github/workflows/`
- `starter-pack/README.md`
- 根目录三文件

本次不改：
- 不把三文件 schema 化
- 不做 dirty/stale/session 缓存优化
- 不接入 GitHub Issues / Linear 适配器
- 不把 manifest 接管 `skills/templates/references` 复制逻辑
- 不修改真实业务项目或全局 Codex Home
- 不创建分支或 worktree

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/scripts/apply-starter-pack.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/templates/project-bootstrap-checklist.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/references/requirements-index.md`
- `starter-pack/project/.agents/references/feature-index.md`
- `starter-pack/README.md`

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、test-driven-development、verification-before-completion
- planning-with-files mode：manual
- Graphify status：skipped
- Graphify action：不使用

## Assumptions
- 当前最真实的痛点是“已有项目安全接入和 hook merge”，不是三文件 schema 或扫描缓存。
- `workflow.manifest.yaml` 可以采用 JSON-compatible YAML，避免引入 PyYAML 等新依赖。
- `apply-starter-pack.sh` 的默认行为必须保持不变；新能力通过显式参数启用。
- bootstrap validate 初期只能 warning-only，strict 作为显式入口。

## Constraints
- 不破坏现有 `apply-starter-pack.sh --profile full` 验证。
- 不覆盖未知 hooks。
- 不把 `PreToolUse` 或 Graphify 自动生成接入 hooks。
- 不引入新依赖。
- 保持 UTF-8（无 BOM）。

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| smoke/eval/CI 预期 | 先加入新能力检查，制造红灯 | base smoke 曾失败 7 项，contract 曾失败 13 项 | done |
| manifest/render/merge/apply | 新增 hooks-only manifest、渲染、merge、显式 apply 参数 | `verify-starter-pack-contract.sh`、full apply smoke、workspace path with spaces | done |
| bootstrap validate | 新增 warning/strict 检查，并接入 smoke | base/full smoke：warning 通过，strict 在模板上失败 | done |
| metadata fields | 模板和 ship-check 增加可选元数据 | base/full smoke grep 通过 | done |
| CI | 新增合同测试 workflow | 本地执行 CI 等价命令通过 | done |
| final verification | base/full/eval/negative/语法/diff 检查 | 全部验证命令退出 0，反向 eval 按预期失败 | done |

## Acceptance criteria
- [x] 默认 apply 行为仍可复制 base/full profile
- [x] `render-hooks.py` 能生成 full profile hooks JSON
- [x] `merge-hooks.py` 能保留未知 hooks，并替换我们管理的 dispatcher hooks
- [x] `apply-starter-pack.sh --merge-hooks` 能在 dry-run 中暴露 merge 动作
- [x] `validate-bootstrap.sh` 默认 warning-only 返回 0，`--strict` 在占位模板上返回非 0
- [x] 模板和 `ship-check` 暴露可选 ID / release metadata
- [x] CI workflow 覆盖 base/full/negative 合同测试
- [x] base smoke、full smoke、eval、negative case、`git diff --check` 通过

## Evidence required before done
- [x] 每个验收项都有对应验证记录
- [x] 每个 `Execution Table` 行都有 `verify` 结果
- [x] 未验证内容已写入 `progress.md` 的未验证部分

## Risks
- 风险 1：manifest 过度泛化会打散现有稳定目录约定；本轮限制为 hooks-only。
- 风险 2：merge-hooks 如果覆盖未知 hook 会破坏用户项目；必须保留未知 hook。
- 风险 3：bootstrap strict 过早阻断会影响试点速度；默认只 warning。
- 风险 4：CI 中 hook 路径测试可能 flaky；只跑合同测试，不跑性能 benchmark。

## Open questions
- 是否下一轮把非 git 工作区根策略作为正式 profile 暴露，而不是只靠 `--hook-root-strategy workspace-absolute`。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-22 | 手工把 full hooks 同步到真实项目 | 可行但暴露已有项目 merge 和非 git 工作区根问题 | 增加 manifest/render/merge，减少手工同步 |
