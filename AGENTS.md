# AGENTS.md

## Repository scope
- 本目录是多项目 Codex 工作流方案仓库，不是业务仓库。
- 不要扫描、推断或修改不存在的业务代码结构。
- 只有用户明确给出业务项目路径和任务时，才进入对应项目；否则只处理本仓库文件。
- 本仓库的主要产物是 `starter-pack/` 和 `codex_multi_project_final_total_v5.md`。

## Instruction priority
- 用户明确要求优先。
- 本文件只约束 `/home/lsy/code/codex-workflow`。
- `starter-pack/global/AGENTS.md` 是要复制到 Codex Home 的跨项目模板，不允许写入项目知识。
- `starter-pack/project/AGENTS.md` 是要复制到真实项目根目录的项目模板，不允许写入本方案仓库状态。
- 如果 Superpowers skill 的默认 worktree、分支、计划目录或并行流程与本文件冲突，以本文件为准。

## Working rules
- 默认使用简体中文，结论先行。
- 修改 starter pack 前，先明确影响 base、full 还是 global。
- 修改复杂任务流程时，同步维护根目录三文件：
  - `task_plan.md`
  - `findings.md`
  - `progress.md`
- 不把业务项目路径、业务账号、部署状态、临时调试结论写入 starter 模板。
- 不自动修改 `/mnt/d/WSL/codex-home`，除非用户明确要求改全局 Codex Home。
- 不自动修改真实业务项目，除非用户明确要求并给出目标路径。
- 不创建分支、worktree 或新依赖，除非用户明确同意。

## Commit contract
- 提交本仓变更时，subject 使用 `<type>(scope?): imperative summary`；常用类型为 `feat`、`fix`、`docs`、`test`、`refactor`、`chore`，实际属于 CI、构建或性能时可用 `ci`、`build`、`perf`。
- subject-only 为默认；当 subject 和 owning decision/task artifact 不能保存必要动机、行为变化或不变量时才写 body。
- body 说明 why、observable change 与 invariant，不写文件清单式 changelog。

## Starter pack boundaries
- 全局模板只放跨项目稳定铁律。
- 项目模板只定义复杂任务分流、项目知识入口、三文件、hooks、Structural Index / Graphify / CodeGraph 治理边界。
- `.agents/references/` 只放长期项目知识模板，不放执行状态。
- `.agents/skills/` 只放 repo-local workflow skill，不复制外部 Superpowers 内容。
- `.agents/templates/` 只放可复制的输出骨架。
- `.codex/hooks.json` 必须保持单一权威入口；新增 hook 只能 merge，不能覆盖。
- Structural Index 不默认启用，不加入自动 rebuild / watch / index hooks；Graphify 只保留显式 refresh 和 stale 标记能力，CodeGraph 只允许项目级显式试点或只读查询。

## Validation
- 修改 base project 后，至少运行 `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`。
- 修改 full profile 后，必须用临时目录通过 `apply-starter-pack.sh --profile full` 后再运行 smoke。
- 修改 eval cases 或相关 smoke 后，必须验证 `run-workflow-evals.sh` 的正向通过和至少一个反向失败场景。
- 修改 shell 脚本后，必须运行 `bash -n` 或 `sh -n`，按脚本 shebang 选择。
- 不能把“模板看起来合理”当成验证通过。
- 源仓库自检使用 `starter-pack/scripts/verify-workflow-self-check.sh`；它只是显式 wrapper，不代表把业务项目 full overlay 部署到本仓库根目录。
- Starter slice 合并前，在最终 revision 上运行一次适用的 source self-check；commit/push 本身不要求重复已通过且未失效的检查。
- 不要为本仓库启用 full profile hooks，不要把 `starter-pack/project/AGENTS.md`、`.agents/scripts/`、`.agents/templates/` 或 `.agents/references/` 复制到根目录作为第二套 overlay。

## Output
- 汇报只保留：改了什么、为什么、怎么验证、剩余风险。
- 如果采用标准化改造而不是最小修复，必须说明长期收益和影响范围。
- 不声称真实业务项目已验证，除非确实在业务项目里运行了对应命令。
