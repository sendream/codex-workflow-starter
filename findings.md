# Findings

## Context
- 项目/模块：`codex-workflow` starter-pack
- 任务：workflow trigger convergence remediation
- 开始时间：2026-05-15

## Key Findings

### Finding 1: Behavior Contract trigger drift
- 来源：第三方审查、Gemini Pro 复评、本地 grep。
- 结论：`AGENTS.md` 已收窄 Behavior / Example Contract 触发口径，但 `workflow-details.md`、`requirements-to-plan` 和 `task_plan.md` 模板仍保留“用户可见行为 / bugfix / 核心逻辑”等宽触发词。
- 影响：fast path / low 小改可能被完整 Behavior Contract 吞掉。
- 决策：S1 accepted；统一为 `complex-task`、`standard` 以上行为变化、字段契约、权限 / 认证、导入导出、需求容易误解、负向 / 边界场景不清，或 `high / release`。

### Finding 2: total guide contains stale skill sketches
- 来源：第三方审查、本地文件检查。
- 结论：`codex_multi_project_final_total_v5.md` 已声明 canonical templates，但仍内嵌旧版 `requirements-to-plan` / `ship-check` 长片段。
- 影响：冷启动或新会话可能读取旧 skill 行为。
- 决策：S1 accepted；删除旧长片段，改为 canonical 文件索引和职责摘要。

### Finding 3: Known-Bad Guard conflicts with fast path
- 来源：第三方审查、本地文件检查。
- 结论：`AGENTS.md` 已说明普通 fast path 单次 lint / test / build 不触发长上下文，但 Known-Bad Path Guard 又写“构建、测试前先查项目约定和常见坑”。
- 影响：Strong Routing 的收窄被 Always-On 旧句子抵消。
- 决策：S2 accepted；Known-Bad Guard 改为环境修复、构建 / 测试基础设施、部署、SSH、浏览器自动化、外部命令失败、重复失败、known-bad 命中或 release/external-system 风险才触发。

### Finding 4: role packet validator has no risk-tier scale
- 来源：第三方审查、本地脚本检查。
- 结论：`validate-role-review-packet.py` 对所有 packet 强制 Review Evidence Index，缺少 light/high 区分。
- 影响：未来 requirements / docs-api / light QA reviewer 复用时流程税过高。
- 决策：S2 accepted；新增 `--strict` / `--risk-tier high|release` 才强制 evidence index，默认只做基础校验。

### Finding 5: scenario snapshot hash is format-only missing
- 来源：第三方审查、本地脚本检查。
- 结论：`source_sha256` 只检查非占位，不检查是否为 sha256 格式。
- 影响：snapshot provenance 可被非 hash 字符串绕过。
- 决策：S2 accepted；本轮先要求 64 位 hex；source excerpt hash 复算留作后续增强。

### Finding 6: behavior eval shell/Python dual source
- 来源：第三方审查、本地脚本检查。
- 结论：behavior fixture 分布在 shell 和 Python runner。
- 影响：长期维护可能漂移。
- 决策：S2 accepted but deferred；本轮只补边界注释，新 fixture 进入 Python runner，暂不做全量迁移。

## Decisions
| decision | result | reason |
|---|---|---|
| 保留当前 workflow 架构 | accepted | 问题是新旧口径漂移，不是架构错误 |
| 优先修 S1 + 小 S2 | accepted | 低风险高收益，避免引入新机制 |
| 不做 shell eval 全量迁移 | deferred | 维护性债务，不阻断本轮 |
| 不实现 source excerpt hash 复算 | deferred | 当前先保证 sha256 字符串质量 |
| 不同步业务项目 | accepted | 用户只要求实现本仓库修复 |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updated | third-party review + local inspection | high | routing policy changes | 收窄 Known-Bad Guard 与 reviewer validator command |
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updated | third-party review + local inspection | high | behavior contract trigger changes | 统一 Behavior / Example Contract 触发口径 |
| `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md` | promote | updated | third-party review + local inspection | high | requirements planning trigger changes | 统一 Scenario Extraction Pass 触发口径 |
| `starter-pack/project/.agents/templates/task_plan.md` | promote | updated | third-party review + local inspection | high | task plan template changes | 统一 Behavior Scenarios 填写条件 |
| `codex_multi_project_final_total_v5.md` | promote | updated | third-party review + local inspection | high | canonical guide changes | 移除旧 skill 长片段 |
| `starter-pack/project/.agents/scripts/validate-role-review-packet.py` | promote | updated | third-party review + behavior eval | high | packet validator behavior changes | 增加 strict/risk-tier 和 sha256 格式校验 |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | promote | updated | local behavior eval | high | packet validator behavior changes | 新增 light/strict/hash 正反例 |

## Local Skill Candidate Log
| item | type | trigger | evidence | decision | notes |
|---|---|---|---|---|---|
| workflow trigger convergence remediation | none | review finding remediation | validation pending | none | 规则修复，不是 repo-local skill 创建任务 |

## Known-Bad Path Promotion
| known-bad path | stable path | decision | target | source evidence | owner / refresh when |
|---|---|---|---|---|---|
| ordinary fast path test/build triggering known-bad context load | only escalate on failure/repeat/known-bad/environment risk | promote | `AGENTS.md` | third-party review + local grep | refresh when routing policy changes |

## Environment Debt
| bad environment / path | stable workaround | production policy | repair trigger | owner / refresh when | status |
|---|---|---|---|---|---|
| not-needed | not-needed | not-needed | not-needed | not-needed | not-needed |

## Reboot Facts
- 当前 active task：workflow trigger convergence remediation。
- 当前阶段：completed。
- 已修改：触发口径、总方案文档、Known-Bad Guard、role packet validator、behavior eval、smoke、README、根三文件。
- 已验证：syntax、python compile、behavior runner、base smoke、workflow eval、starter contract、full profile temp git smoke、`git diff --check`。
- 证据目录：`.agent-state/runs/20260515-trigger-convergence/`。
- 不做：业务项目同步、commit、push。
