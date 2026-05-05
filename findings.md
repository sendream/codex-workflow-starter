# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：最终版工作流轻量加固
- 日期：2026-05-05

## Key Findings

### Finding 1
- 来源：最终评审意见 + 本地复核 `.agents/` 默认控制目录语义
- 结论：运行态写入继续放在 `.agents/state` / `.agents/runs` 会和 workflow 控制目录混用，长期项目容易污染、被保护路径限制或被误提交。
- 影响：新写入统一迁到 `.agent-state/`；旧路径只做兼容读取。
- 是否需要调整计划：是

### Finding 2
- 来源：`starter-pack/project/.agents/scripts/run-workflow-evals.sh` 原有行为
- 结论：原 eval 更偏 Markdown case 结构检查，不能证明 tooling-router run evidence、approval gate 等关键行为真的符合预期。
- 影响：新增最小 deterministic behavior eval，覆盖 `.agent-state/runs` 写入和 `approval-required` 不执行命令。
- 是否需要调整计划：是

### Finding 3
- 来源：full profile hooks 设计复核
- 结论：hooks 是否真的可用取决于 `codex_hooks` feature flag、repo trust、hook root、Python、state dir 可写、strict flag、未知 hooks 和并发命令 hook 风险。
- 影响：新增 `verify-hooks-runtime.sh`，只诊断不自动修改，避免把 hooks 状态变成黑盒。
- 是否需要调整计划：是

### Finding 4
- 来源：review severity 和 `Risk Tier` 命名冲突复核
- 结论：如果 code review 继续用 High/Medium/Low，会和任务 `Risk Tier: high/release` 混淆。
- 影响：review findings 使用 `S0 Blocker / S1 Critical / S2 Major / S3 Minor`。
- 是否需要调整计划：是

### Finding 5
- 来源：外部 skill catalog 接入复核
- 结论：外部 skill 可以作为项目自选 catalog，但必须先验证触发边界、冲突、权限、产物和退出条件；否则容易创建第二套计划/进度/发布状态。
- 影响：External Skill Intake 增加 trigger eval / collision / permission / expected artifacts / exit criteria。
- 是否需要调整计划：是

### Finding 6
- 来源：Docs Freshness 触发范围复核
- 结论：API/SDK/云服务/依赖/部署/鉴权/浏览器自动化等任务需要新鲜官方资料；普通业务 bug 或纯重构默认联网会增加流程税和 prompt injection 风险。
- 影响：Docs Freshness 只条件触发，结果只进入 `findings.md`，不直接成为执行指令。
- 是否需要调整计划：是

### Finding 7
- 来源：风险动作确认规则复核
- 结论：普通 workspace 内代码编辑、测试、lint、构建不需要人工确认；真正需要确认的是提交/推送、外部写、破坏性操作、生产或敏感操作。
- 影响：工作流保留高自动化，同时在风险动作前阻断确认。
- 是否需要调整计划：是

### Finding 8
- 来源：用户授权后复查两个业务项目的 `verify-hooks-runtime.sh --format json` 与 Codex Home `config.toml`
- 结论：两个业务项目已在 Codex config 中标记 `trust_level = "trusted"`；`degraded` 是脚本未解析 `projects` trust 配置导致的误报。
- 影响：需要让 `verify-hooks-runtime.sh` 读取 `config.toml` 的 WSL / Windows 路径 trust 配置，并在 smoke 中加入 trusted project 回归。
- 是否需要调整计划：是

## Decisions

### Decision 1
- 决策内容：新增 `.agent-state/`，迁移新写入运行态。
- 原因：隔离 workflow 控制文件和可写运行态，降低长期项目污染。
- 备选方案为什么不用：继续写 `.agents/state` / `.agents/runs` 会保留已知风险。

### Decision 2
- 决策内容：`.agents/tasks` 暂不迁移，但限定为完成任务 handoff 归档。
- 原因：任务归档是可交接资产，不是运行态 cache；迁移会破坏已有心智模型。
- 备选方案为什么不用：全量迁移 `.agents/tasks` 会让长期归档位置不稳定。

### Decision 3
- 决策内容：behavior eval 先做最小确定性覆盖，不引入完整 agent eval 平台。
- 原因：当前收益最高的是证明关键脚本行为；完整 LLM trace eval 可后续扩展。
- 备选方案为什么不用：一次性接入复杂 eval harness 会显著增加维护成本。

### Decision 4
- 决策内容：普通 workspace 编辑无需确认，风险动作前确认。
- 原因：保持自动化和低流程税，同时守住不可逆/外部影响边界。
- 备选方案为什么不用：所有代码编辑都确认会拖慢开发；完全不确认会放大 push、删除、生产、密钥风险。

### Decision 5
- 决策内容：`verify-hooks-runtime.sh` 直接解析 Codex `config.toml` 的 `[projects] trust_level`，并兼容 WSL `/mnt/<drive>/...` 与 Windows `C:\...` / `\\?\C:\...` 路径。
- 原因：project trust 是本地配置事实，脚本只提示“unknown”会制造误报。
- 备选方案为什么不用：要求用户每次人工解释 `degraded` 会降低 self-check 的价值。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `starter-pack/README.md` | yes | done | 对外说明 `.agent-state`、review severity、Docs Freshness、hooks runtime self-check |
| `codex_multi_project_final_total_v5.md` | yes | done | 同步最终设计原则 |
| `starter-pack/project/AGENTS.md` | yes | done | 固化运行态边界和风险动作确认 |
| `workflow-details.md` | yes | done | 承接 Runtime State、Docs Freshness、External Skill Intake trigger eval |
| `code_review.md` | yes | done | 固化 `S0/S1/S2/S3` |

## Reboot facts
- 当前阶段：已完成。
- 已完成：`.agent-state`、behavior eval、hooks runtime self-check、review severity、docs freshness、external skill trigger eval、document profile 路径同步。
- 已验证：base smoke、full profile apply+smoke、document ingestion apply+smoke、starter contract 均通过；已补 trust 识别回归。
- 下一步：等待用户决定是否提交/推送/同步。
