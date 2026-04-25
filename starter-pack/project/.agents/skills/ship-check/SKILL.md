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
- `.agents/references/tooling-map.md`，仅当 `Verification Matrix` 或当前风险要求工具检查时读取
- 改动文件列表或 diff 摘要
- 测试结果
- 手工 QA 记录，若有
- 需要同步的文档或配置项，若有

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

## Workflow
1. 读取 `feature-index.md`，确认当前功能范围、状态、测试入口和手工 QA 入口。
2. 对照本次改动，列出已覆盖的功能点。
3. 明确列出未覆盖、部分覆盖或条件覆盖的功能点。
4. 对照 `Verification Matrix` 汇总自动化验证结果，并标出缺失验证。
5. 如果当前 `Risk Tier` 是 `high` 或 `release`，先运行 `.agents/scripts/tooling-router.py --mode plan` 查看本次匹配工具。
6. 如果 router 选择了状态为 `available` / `required` 的工具，运行 `.agents/scripts/tooling-router.py --mode run`，并把结果写入 `progress.md`。
7. 如果 tooling map 中存在 `block` 工具，必须有通过记录或明确标记为不可交付。
8. 如果需要手工验证，整理成可执行 checklist。
9. 检查 `Issue ID`、`PR ID`、`Release note` 是否需要同步；没有 tracker 时标记为 optional，不强制阻塞。
10. 检查是否有遗漏的文档更新、配置更新、迁移步骤或发布前置动作。
11. 给出明确交付建议，并写清条件和风险。
12. 把结论同步到 `progress.md` 的 `Validation`、`Delivery Metadata`、`Next Action`、`Blocked By` 和 `Handoff`。

## Guardrails
- 不把“代码已经写完”当成可交付。
- 未验证项必须单列，不要混在结论里。
- 如果交付条件依赖额外动作，必须写成显式条件。
- 代码质量问题仍然要回到 `code_review.md` 收口，不在这里替代评审。
- 不默认运行 tooling map 里的所有工具；只检查当前风险和改动类型需要的项。
- 未登记或非 `block` 工具缺失时，只记录风险，不自动判定不可交付。
- 不手工实现工具选择逻辑；统一通过 `tooling-router.py` 读取 `Verification Matrix` 和 `tooling-map.md`。
