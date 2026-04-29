---
name: ship-check
description: "按功能清单、验收标准、测试结果和手工 QA 项核对当前改动是否具备交付条件。仅在显式点名 `ship-check` 或项目 `AGENTS.md` 明确要求执行此步骤时使用。"
---

# Ship Check

## Purpose
只在显式触发时使用。

这个 skill 只回答“当前改动能不能交付”，不替代代码评审。

## Inputs
- `.agents/references/feature-index.md`
- 相关 `Requirement ID` / `Feature ID`
- 可选 `Issue ID` / `PR ID` / `Release note`
- `task_plan.md` 的 `Risk Tier`、`Requirement Contract` 和 `Verification Matrix`
- `task_plan.md` 的 `Impact Scope` 和 `Execution Table` slice 验证状态
- `task_plan.md` 的 `Architecture Impact`
- `.agents/references/tooling-map.md`，仅当 `Verification Matrix` 或当前风险要求工具检查时读取
- 改动文件列表或 diff 摘要
- 测试结果
- 手工 QA 记录，若有
- 需要同步的文档或配置项，若有
- `progress.md` 的 `Changed Files Manifest`、`Verification Waivers` 和 `Browser / UI Evidence`
- `progress.md` 的 `Run Evidence`，以及 `.agents/runs/<run_id>/` 中的关键 artifact（如存在）
- `findings.md` 的 `Knowledge Promotion`

## Output
产出：
1. 已实现项
2. 未完成项
3. 测试覆盖状态
4. 手工验证清单
5. 文档 / 配置 / 发布前置项缺口
6. 剩余风险
7. Release note 建议：无需 / 建议内容 / 待补
8. 交付建议：yes / no / yes with conditions
9. Tooling gaps：无 / 已满足 / 未运行但非阻断 / 阻断项失败
10. Dirty / artifact risk：无 / 已隔离 / 待清理 / 阻断
11. Verification waiver：无 / 条件接受 / 不可接受
12. Architecture impact：none / updated / deferred-with-reason / missing
13. Knowledge promotion：not-needed / updated / deferred-with-reason / missing

## Workflow
1. 读取 `feature-index.md`，确认当前功能范围、状态、测试入口和手工 QA 入口。
2. 对照本次改动，列出已覆盖的功能点。
3. 明确列出未覆盖、部分覆盖或条件覆盖的功能点。
4. 对照 `Verification Matrix` 汇总自动化验证结果，并标出缺失验证。
5. 如果当前 `Risk Tier` 是 `high` 或 `release`，先运行 `.agents/scripts/tooling-router.py --mode plan` 查看本次匹配工具；如果 `progress.md` 没有 `tooling-router` 记录，先补记录。
6. 如果 router 选择了状态为 `available` / `required` 的工具，运行 `.agents/scripts/tooling-router.py --mode run`，并把 `.agents/runs/<run_id>/tooling-router-result.json` 或替代证据写入 `progress.md` 的 `Run Evidence`。
7. 如果 router 返回 `approval-required`，不得把对应工具写成已通过；先取得用户确认后再用 `--approved` 执行，或在 `Verification Waivers` 写明跳过原因。
8. 如果 tooling map 中存在匹配的 `block` 工具，必须有通过记录或明确标记为不可交付。
9. 对照 `git status --short`、diff 摘要或交付清单，补齐 `Changed Files Manifest`；`release` 任务必须区分本任务改动、既有脏文件、生成物和部署包；多人协作、多子仓库或已有脏文件时，必须记录 `repo / branch / base` 和 `collaboration notes`。
10. 对失败、超时、不可运行或被替代验证覆盖的必需检查，补齐 `Verification Waivers`；没有 owner、后续动作或替代证据时，不得给出无条件 `yes`。
11. 如果是 `release` 级 UI / 浏览器改动，补齐 `Browser / UI Evidence`，至少记录截图、trace、report、CDP check 或明确跳过原因。
12. 如果需要手工验证，整理成可执行 checklist。
13. 检查 `Issue ID`、`PR ID`、`Release note` 是否需要同步；没有 tracker 时标记为 optional，不强制阻塞。
14. 检查是否有遗漏的文档更新、配置更新、迁移步骤或发布前置动作。
15. 如果 `Architecture Impact` 是 `yes`，检查是否已更新 `architecture-notes.md`，或是否有明确不更新理由。
16. 检查 `Execution Table` 的每个 slice 是否有输入、输出、验收和验证结果；缺失时不得给出无条件 `yes`。
17. 如果任务准备 commit / push，检查 `progress.md` 是否有 Push Gate、Red-team Review 和敏感操作记录；普通任务可标记为轻量通过，`high` / `release` 必须写明结论。
18. 检查 `findings.md` 的 `Knowledge Promotion`：重复错误、环境坑、架构决策、项目入口和功能状态是否需要沉淀到 `README.md` 或 `.agents/references/`；不需要时写明原因。
19. 检查 `Handoff` 的归档建议和归档状态，不得沿用上一任务的归档路径。
20. 给出明确交付建议，并写清条件和风险。
21. 把结论同步到 `progress.md` 的 `Validation`、`Run Evidence`、`Changed Files Manifest`、`Verification Waivers`、`Browser / UI Evidence`、`Red-team Review`、`Sensitive Operations`、`Delivery Metadata`、`Next Action`、`Blocked By` 和 `Handoff`。

## Guardrails
- 不把“代码已经写完”当成可交付。
- 未验证项必须单列，不要混在结论里。
- 如果交付条件依赖额外动作，必须写成显式条件。
- 代码质量问题仍然要回到 `code_review.md` 收口，不在这里替代评审。
- 不默认运行 tooling map 里的所有工具；只检查当前风险和改动类型需要的项。
- 未登记或非 `block` 工具缺失时，只记录风险，不自动判定不可交付。
- 不手工实现工具选择逻辑；统一通过 `tooling-router.py` 读取 `Verification Matrix` 和 `tooling-map.md`。
- 没有 evidence 的必需验证不能被写成已通过；只允许写成未验证或 waiver。
- `release` 任务没有 `Changed Files Manifest` 时，不得给出无条件 `yes`。
- stale archive path、未解释的验证豁免、未隔离的部署产物都必须写成条件或阻断项。
- 不要求所有任务更新 README 或 references；只要求复杂任务收口时明确是否需要沉淀。
