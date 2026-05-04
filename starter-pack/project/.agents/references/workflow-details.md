# Workflow Details

Last updated: 待填写
Owner: 待填写
Source of truth: project `AGENTS.md`
Refresh when: 复杂任务路由、验证、缺陷闭环、handoff 或交付规则变化时更新

> 本文件承接项目 `AGENTS.md` 的执行细节。只有触发对应任务类型时才读取；不要把一次性任务状态写入这里。

## Template Scaling
三文件是复杂任务心智模型，不是所有字段都必须写满。

- `low` 或边界清晰的 `standard` 任务：只填写目标、风险、范围、负向约束、最小验证、当前状态和必要证据；无关字段写 `not-needed`。
- `high` / `release` 任务：保留 Requirement Contract、Negative Constraints、Verification Matrix、Execution Table、Changed Files Manifest、waiver、handoff 和 review 证据。
- fast path 不强制启用三文件；任务中途风险扩大时，再升级为复杂任务并补齐最小必要字段。

## Minimal Viable Design
- 先回答“满足当前需求的最小稳定改动是什么”，再考虑标准化改造。
- 不新增当前需求用不到的抽象、配置、兼容层、fallback 或 just-in-case 逻辑。
- 每个被修改文件都应能追溯到 `Requirement Contract`、`Execution Table` 或明确的修复清理。
- 无关顺手优化只记录建议，不直接改。

## Brainstorming Design Gate
`brainstorming` 采用分级 Design Gate，不是所有任务都走完整 spec。

| Tier | 触发条件 |
|---|---|
| `not-needed` | typo、明确单点小 bug、纯验证、纯部署状态确认、影响范围清晰且无需设计取舍 |
| `light` | 产品行为变化、UI / 交互变化、API 或数据模型变化、跨前后端、跨模块、用户要求“按你的建议实现” |
| `full` | 大功能、架构调整、权限 / 认证 / 数据库 / 生产发布高风险改造，或设计不清会明显造成返工 |

执行要求：
- `light` 在 `task_plan.md` 的 `Design Checkpoint` 记录 Options、Decision、Trade-offs、User approval。
- `full` 可写入 `docs/superpowers/specs/YYYY-MM-DD-topic-design.md`，但不是默认流程。
- `not-needed` 不是永久豁免；只读、验收、部署确认或排障一旦转为代码行为变更、数据流变更、生产修复或跨模块改动，必须重判。
- visual companion 只在 UI 视觉问题确实需要展示时显式询问。

## Phase Change Gate
阶段切换是防返工的轻量闸门，不等于 full spec。

触发条件：
- 从只读理解、验收测试、问题定位转为代码行为变更、API / 数据流变更、部署修复或生产操作。
- 实际影响范围从 `visible / file-linked` 扩大到 `cross-package / external-system`。
- 验证矩阵新增必须项、原必需验证失败并需要替代方案，或缺陷从 `no-repro` 转为可复现。

执行要求：
- 重读 `task_plan.md` 的 Goal、Requirement Contract、Negative Constraints、Verification Matrix 和当前 Execution Table 行。
- 重判 Design Gate、Risk Tier、Architecture Impact、Test Strategy 和 Sensitive Operations。
- `light` 以上在 `Design Checkpoint` 或 `progress.md` 中写 5 行以内：Options、Decision、Trade-offs、验证变化、是否需要用户确认。
- 不要求为明确小修复写完整 spec；目标是阻止“验收中顺手改代码”绕过设计和验证。

## Verification / Evidence
复杂任务的验证必须写成矩阵，而不是一句“已测试”。

- `low`：记录直接相关的最小验证。
- `standard`：至少记录 focused test / lint / typecheck 中与改动匹配的项。
- `high`：记录自动化验证、人工 QA、文档/配置同步、回退点和未验证风险。
- `release`：额外记录发布前置项、环境确认、回归范围、release note、变更清单和回退点。

Evidence rule：
- 必需验证必须有 evidence：命令、exit code、`.agents/runs/<run_id>/...` artifact、截图路径、trace/report、接口响应摘要或人工 QA 记录。
- 工具运行的详细 stdout / stderr / JSON 优先写入 `.agents/runs/<run_id>/`；`progress.md` 只写摘要、结果和 artifact 路径。
- `.agents/runs/<run_id>/manifest.json` 是可选但推荐的 run 索引，用来列出本轮 run 的工具、状态、exit code 和 artifact 清单。
- 每个验收项必须映射到至少一种 evidence method。
- `optional` 或明确 `not-needed` 的检查不需要长篇 waiver。
- 必需验证失败、超时、不可运行或被替代验证覆盖时，写入 `progress.md` 的 `Verification Waivers`。
- `release` 级 UI / 浏览器改动必须在 `progress.md` 的 `Browser / UI Evidence` 记录截图、trace、report、CDP check 或跳过原因。

## Test Strategy Ladder
按改动类型选择最小必要测试阶梯，不默认全量测试。

| change type | 最小测试阶梯 |
|---|---|
| 文档 / 规则 / 模板 | diff review + smoke / contract |
| 纯前端展示 / UI | 静态检查或构建 + 目标页面浏览器回归；release 级记录 Browser / UI Evidence |
| API / 服务逻辑 | focused unit / service test + 目标接口 smoke |
| 数据库 / 迁移 / 数据修复 | dry-run / schema check + 目标表备份或回退点 + focused data verification |
| 认证 / 权限 / 租户隔离 | 正向 + 反向权限验证；不得只跑 happy path |
| 跨前后端 / 三端联调 | 后端 focused test + 前端构建/页面回归 + API/浏览器端到端证据 |
| 部署 / 生产回归 | 构建产物校验 + 备份/回退点 + 健康检查 + 目标业务链路复验 |

## Defect Management
缺陷管理是三文件内的轻量闭环，不是独立 tracker。

触发条件：
- 修复 bug、回归、测试失败、生产问题或用户可复现异常。
- `Verification Matrix` 中有必需验证失败、超时、flaky 或被 waiver 替代。
- 同一问题进入 3-Strike protocol，或需要跨会话继续定位。

记录位置：
- `findings.md` 的 `Defect Records` 记录复现、期望/实际、环境、严重度、优先级、影响范围、根因、修复策略、回归证据和状态。
- `task_plan.md` 的 `Defect Closure Criteria` 记录关闭条件。
- `progress.md` 的 `Defect Status` 记录状态、owner、验证证据和是否允许交付。

规则：
- 修复前必须先有复现证据：失败测试、失败命令、接口返回、浏览器步骤、截图/trace 或人工可复现记录。
- 无法复现时写明 `no-repro`、替代验证和 owner；不得把猜测修复标记为 `verified`。
- 修复后必须有回归证据，且能对应修复前的复现路径。
- 状态只用：`open -> triaged -> fixing -> fixed -> verified -> closed`；无法稳定复现写 `no-repro`，验证豁免写 `waived`，不适用写 `not-needed`。

## Failure Loop Guard
- 同一编译、测试、登录、部署、浏览器或数据检查错误连续失败 3 次，必须停止盲目重试。
- 停止后把已尝试路径、最新错误、当前假设和下一种不同方案写入 `findings.md` 的 `Errors / Failed Attempts`，并更新 `progress.md`。
- 第 2 次失败后，下一次尝试必须改变假设、命令、输入、路径、验证方式或技术路线。
- 涉及生产、数据库、权限、认证或部署时，不等到第 3 次；一旦可能扩大损害，先停下说明风险和回退点。

## Workflow Trace
复杂任务必须在 `progress.md` 中记录实际流程轨迹：
- Superpowers、brainstorming、risk_tier、impact_scope、read_before_decide。
- project-context、requirements-to-plan、planning-with-files、tooling-map、tooling-router、verification_matrix、test_strategy。
- Graphify、ship-check、code_review、red_team、sensitive_guard、push_gate。
- 按实际使用状态记录，不把未运行工具写成已通过。

## Tooling Integration
- `.agents/references/tooling-map.md` 是外部确定性工具的唯一登记入口。
- `.agents/scripts/tooling-router.py` 是按需选择和运行工具的唯一入口。
- 不默认运行所有工具；只按 `Risk Tier`、改动类型和项目 owner 标记选择必要工具。
- router 不自动安装工具，不运行未配置命令的候选工具，不把 `trial` 工具纳入默认执行。
- `Approval: required` 的工具未获批准时，router 只能返回 `approval-required`。
- `release` 任务中，`secret-scan`、`dependency-scan` 或匹配的 `block` 工具若 disabled / missing / skipped，必须在 `Verification Waivers` 或 Tooling gaps 写明原因、替代检查、owner 和后续动作。
- Graphify、Repomix、MarkItDown 等重上下文工具保持显式触发，不写入默认自动 hooks。

## Dirty Worktree Classifier
push 前的脏工作区判断优先用结构化分类，避免只看 `git status` 长列表。

- 推荐入口：`.agents/scripts/classify-worktree-dirty.py --format json`。
- 分类至少区分：`sensitive`、`generated`、`workflow-state`、`source-or-doc`、`large`。
- `high` / `release` 任务要把摘要写入 `progress.md` 的 `Changed Files Manifest` 或 Push Gate Evidence。
- 出现 `.env`、私钥、token、数据库文件、缓存、部署包、日志、大文件或无关生成物时，默认不 push；除非已从 staged diff 排除并记录原因。
- 脚本只是辅助证据；最终仍以 staged diff、用户授权和项目规则为准。

## Handoff / Compaction
- 一个线程只处理一个清晰阶段，不把整个项目塞进一个线程。
- 同一问题若被纠正 2 次仍未走对，优先开新线程。
- 阶段切换、上下文过脏、进入 review / verify 时，写 handoff。
- `findings.md` 或 `progress.md` 明显膨胀、remote compact 失败、会话接近上下文上限时，先归档压缩三文件并开新会话。
- 切换复杂任务前，按 `.agents/tasks/README.md` 归档当前三文件。

## Long-Term Knowledge
长期知识统一放入：
- `.agents/references/project-conventions.md`
- `.agents/references/architecture-notes.md`
- `.agents/references/common-pitfalls.md`
- `.agents/references/requirements-index.md`
- `.agents/references/feature-index.md`
- `.agents/references/tooling-map.md`
- `.agents/references/browser-regression.md`，仅在项目启用浏览器回归 profile 时使用。

重复出现的环境坑、构建坑、WSL / Windows / 浏览器回归坑，不能只留在 `findings.md`；确认稳定后通过 `Knowledge Promotion` 判断是否沉淀到 README 或 references。

复杂任务收口时必须给出 Knowledge Promotion Decision：
- Decision values：`promote / defer / none`。
- `promote`：已更新 README、architecture-notes、project-conventions、common-pitfalls、requirements-index 或 feature-index。
- `defer`：结论可能稳定但本轮不更新，写明 owner / follow-up。
- `none`：没有可沉淀的长期知识，写明原因。

## Graphify
- Graphify 只在项目按需启用，不全局默认开启。
- 状态以 `.agents/references/project-conventions.md` 为准：`disabled / missing / enabled-fresh / enabled-stale`。
- `enabled-fresh` 可作为结构理解依据；`enabled-stale` 只能作为历史参考。
- 受控刷新入口是 `.agents/scripts/graphify-refresh.sh`；先 `--dry-run`，用户确认后才 `--yes`。
- Graphify 只做复杂项目理解加速层，不替代 planning、review、verification、ship-check。
- 不把 Graphify 自动刷新写入 `.codex/hooks.json`。

## Hooks / Evaluation
- 每个项目只允许一个权威 `.codex/hooks.json` 入口；新增 hook 必须 merge，不覆盖。
- hooks 不做核心执行，只做提醒、检查、阻断。
- 不加入 Graphify 自动生成图谱逻辑。
- 修改 project-context、requirements-to-plan、ship-check、模板、Graphify 或本文件后，至少运行 workflow smoke。
