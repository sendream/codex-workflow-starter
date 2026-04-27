# Task Plan

## Task
把 Codex 内置 `$skill-creator` 融入 starter-pack 的 repo-local skill 制作流程。

## Current phase
- 阶段：执行中
- 最近计划同步时间：2026-04-27

## Goal
- [x] 明确 repo-local workflow skill 与 Codex Home 全局 skill 的边界
- [x] 在项目 `AGENTS.md` 加入 `$skill-creator` 制作规则
- [x] 新增 `.agents/scripts/validate-local-skills.py`
- [x] 增加 skill authoring eval case
- [x] 更新 base/full smoke 并验证
- [x] 提交并推送

## Traceability
- Requirement ID：workflow-skill-creator-authoring
- Feature ID：starter-pack-repo-local-skill-governance
- Issue ID：optional
- PR ID：optional
- Release note：建议：repo-local skill 制作对齐 Codex `$skill-creator`

## Risk Tier
- Tier：standard
- 理由：修改 starter-pack workflow 规则、脚本和 smoke/eval，但不改变业务项目代码和默认运行路径。
- 流程强度：focused verification + local checklist

## Requirement Contract
- 需求来源：用户要求开始优化“能否调用 Codex 本身自带 `$skill-creator`”。
- 目标：让新增/修改 `.agents/skills/**/SKILL.md` 时优先按 `$skill-creator` 规范制作，同时保持项目本地 skill 不污染全局 Codex Home。
- 非目标：不把现有 repo-local skill 迁移到 Codex Home；不复制 Superpowers plugin skill；不新增重型自动 hooks。
- 验收标准：base smoke、eval、full profile smoke、脚本语法、diff check 通过。
- 变更边界：starter-pack project/full profile smoke、README、方案文档、根三文件。

## Design Checkpoint
- Brainstorming：not-needed
- Options：
  1. 把 workflow skill 全部迁移到 Codex Home：自动发现更强，但项目版本耦合和污染风险高。
  2. 只写文档建议使用 `$skill-creator`：改动小，但缺少可验证合同。
  3. 保持 repo-local skill，新增 `$skill-creator` authoring 规则和本地 validator：采用。
- Decision：采用方案 3。
- Trade-offs：增加一个轻量校验脚本，但不增加日常 fast path 流程税。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/scripts/validate-local-skills.py`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/evals/case-21-skill-authoring.md`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次不改：
- 不改 Codex Home
- 不改业务项目
- 不新增全局 skill

## Architecture Impact
- Impact：none
- 影响边界：只增加 workflow skill 制作合同，不改变 starter-pack 分层。
- 决策：not-needed
- 是否更新 `architecture-notes.md`：not-needed

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/scripts/validate-local-skills.py`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/evals/`
- `starter-pack/README.md`

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、skill-creator、writing-skills、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：not-needed
- Tooling router：not-needed

## Assumptions
- Codex 内置 `$skill-creator` 可作为制作规范，但项目模板不能依赖固定本机 Codex Home 路径。
- repo-local skill 应随项目版本控制，不能自动复制全局外部 skill。
- 本地 validator 只校验可移植硬合同；复杂设计质量仍由 `$skill-creator` 和 review 判断。

## Constraints
- 不新增第三方依赖。
- 不把项目知识写入全局 skill。
- 不扩大 hooks 自动化。
- 保持 UTF-8（无 BOM）。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| Python script | `python3 -m py_compile`、validator 自测 | none | none | block |
| workflow smoke/eval | base smoke、eval、full profile smoke | none | none | block |
| docs/rules | `git diff --check`、内容复核 | none | 低流程税检查 | warn |

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| `AGENTS.md` / README / 方案文档 | 增加 repo-local skill authoring 规则 | smoke + diff review passed | done |
| `validate-local-skills.py` | 新增 skill contract validator | py_compile + smoke passed | done |
| smoke/eval | 增加 case-21 和 validator 断言 | base/full/eval passed | done |
| 根三文件 | 同步当前任务状态 | 人工检查 | done |

## Acceptance criteria
- [x] 修改 skill 时的规则明确使用 `$skill-creator`
- [x] repo-local skill 不被要求安装到 Codex Home
- [x] validator 能校验 name、description 和目录名一致
- [x] smoke/eval 覆盖 skill authoring
- [x] 验证通过并推送

## Evidence required before done
- [x] `python3 -m py_compile .agents/scripts/validate-local-skills.py`
- [x] `validate-local-skills.py` 通过
- [x] `$skill-creator` quick_validate 通过
- [x] base smoke 通过
- [x] eval 通过
- [x] full profile smoke 通过
- [x] `git diff --check` 通过
- [x] push 成功

## Risks
- 风险 1：把 `$skill-creator` 写成硬依赖会降低可移植性；通过本地 validator 避免。
- 风险 2：validator 过严阻碍项目试点；当前只校验硬合同，不检查风格细节。

## Open questions
- 无。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
