# Code Review Guide

## Role boundary
- `ship-check` 只回答：能不能交付。
- `code_review` 只回答：代码质量、变更风险和可维护性是否达标。

## Review tiers
- `not-needed / local-checklist / superpowers-review`
- `not-needed`：纯文档、纯注释、纯格式化、纯文案或其他无行为变化改动。
- `local-checklist`：默认档位。普通 bugfix、小功能、低风险重构、影响范围清晰的代码改动，直接按本文件清单检查。
- `superpowers-review`：大功能、跨模块、标准化改造、权限 / 认证 / 数据库 / 计费 / 部署高风险改动、合并前关键收口，或用户明确要求更强 review。

## Risk Tier
开始 review 前先确认 `task_plan.md` 的 `Risk Tier`：
- `low`：通常 `not-needed` 或最小 local checklist。
- `standard`：默认 `local-checklist`。
- `high`：至少 `local-checklist`，并检查是否需要工具辅助 review 或升级 `superpowers-review`。
- `release`：必须结合 `ship-check`、发布前置项、回退点和未验证风险收口。

## Escalation rule
- 只要有代码行为变化，默认至少走 `local-checklist`，不能直接记为 `not-needed`。
- 需要调用 Superpowers `requesting-code-review` / reviewer 子代理时，必须先得到用户明确同意。
- 如果当前会话没有子代理权限、用户未授权或运行时不支持，就先完成 `local-checklist`，并明确记录没有执行 `superpowers-review` 的原因和风险。
- 如果当前 `Risk Tier` 是 `high` 或 `release`，先查看 `.agents/references/tooling-map.md` 是否有相关 `warn` 或 `block` 工具；只运行与本次改动匹配的工具，不默认跑全量工具。
- 工具选择必须优先使用 `.agents/scripts/tooling-router.py --mode plan`；需要执行时使用 `.agents/scripts/tooling-router.py --mode run`，不要在 review 中手工复制一套工具路由逻辑。
- `release` review 必须查看 `progress.md` 的 `Changed Files Manifest`、`Verification Waivers` 和 `Browser / UI Evidence`；缺失时作为交付风险提出。

## Review checklist

### 1. Requirement alignment
- 这次改动是否真的解决了任务目标？
- 是否顺手扩大了任务范围？
- 是否存在半改半留的状态？

### 2. Architecture / consistency
- 是否符合仓库既有分层、目录结构和依赖方向？
- 是否复用了仓库里已有的成熟模式？
- 是否引入了新的不一致实现？
- 如果 `task_plan.md` 的 `Architecture Impact` 是 `yes`，架构说明或不更新理由是否充分？

### 3. Simplicity
- 是否有更简单的实现？
- 是否引入了不必要的抽象、配置、兼容逻辑？
- 是否增加了重复代码？

### 4. Risk / safety
- 是否碰到了数据库、认证、密钥、计费、权限、删除、生产配置等关键路径？
- 是否说明了影响范围和回退点？
- 是否把失败路径和边界情况考虑清楚？

### 5. Validation
- 是否跑了最小必要验证？
- 测试、lint、类型检查或人工验证是否与改动相匹配？
- `Verification Matrix` 是否覆盖本次改动类型？
- `.agents/references/tooling-map.md` 中与当前风险匹配的 `block` 工具是否已通过，或已明确说明未运行原因？
- 必需验证失败、超时或被替代时，`Verification Waivers` 是否说明了原因、替代证据、owner 和后续动作？
- 未验证部分是否说清楚原因和风险？

### 6. Handoff quality
- `task_plan.md`、`findings.md`、`progress.md` 是否同步更新？
- `Changed Files Manifest` 是否区分了本任务改动、既有脏文件、生成物和部署包；多人协作或多子仓库场景是否记录了 `repo / branch / base` 和 `collaboration notes`？
- 需要更新的 README、references、ADR 或配置说明是否已更新，或在 `Knowledge Promotion` 写明不更新理由？
- 下一阶段起点和最大风险是否写清楚？

## Output style
- 先列问题，再给结论。
- 问题按严重程度排序，并给出文件或位置。
- 如果没有发现明确问题，直接写“未发现明确问题”，再补剩余风险或验证空白。

## Tool-assisted review
工具只辅助确认事实，不替代 reviewer 判断。

- 先运行 `.agents/scripts/tooling-router.py --mode plan` 查看当前 `Risk Tier` 和 `Verification Matrix` 会选择哪些工具。
- 如果进入高风险或发布级收口，并且 tooling map 中存在 `available` / `required` 的匹配工具，运行 `.agents/scripts/tooling-router.py --mode run`。
- 结构化搜索 / 批量影响面：按 `tooling-map.md` 查看是否启用 ast-grep 或等效工具。
- 密钥和配置风险：按 `tooling-map.md` 查看是否启用 Gitleaks 或等效工具。
- 安全敏感代码：按 `tooling-map.md` 查看是否启用 Semgrep、CodeQL 或等效工具。
- Java / Spring 迁移：按 `tooling-map.md` 查看是否启用 OpenRewrite 或等效工具。
- 大范围上下文打包：按 `tooling-map.md` 查看是否显式使用 Repomix 或等效工具。

如果工具未登记、未安装或阻断策略不是 `block`，不得把未运行工具写成交付阻断；只能记录为建议或风险。

## Recording requirement
- 在 `progress.md` 的 `Workflow Trace` 里记录 `code_review` 实际档位：`not-needed / local-checklist / superpowers-review`。
- 如果选择 `not-needed`，写明“为什么是无行为变化”。
- 如果选择 `superpowers-review` 但没有真正执行，写明阻塞原因，例如“未获用户明确同意”或“当前运行时不支持子代理”。
