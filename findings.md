# Findings

## Active Task
- Active task id: `20260611-workflow-rule-convergence`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| WC-F1 | `review-only / plan-only` 需要在 complex-task 和 planning-with-files 之前生效。 | S1 | accepted | 已加入 AGENTS 和 planning-with-files。 |
| WC-F2 | Risk Tier 与 Impact Scope 表述混用，`external-system` 容易被误读成 Risk Tier。 | S1 | accepted | 已统一为 Risk Tier high/release 或 Impact Scope=external-system。 |
| WC-F3 | role-review packet 的 allowed_actions 只检查正向包含，不能拒绝危险动作。 | S1 | accepted | validator 现在拒绝 write/deploy/push/secrets 等出现在 allowed_actions。 |
| WC-F4 | dynamic campaign sanitizer 和 forbidden field 检查不够深。 | S1 | accepted | sanitizer 需 schema/hash；manifest/metrics 递归扫描禁止字段。 |
| WC-F5 | evidence waiver validator 会把命令文本里的路径当成 replayable evidence。 | S1 | accepted | 命令文本不再算 artifact；模板默认 skipped。 |
| WC-F6 | full profile 覆盖 base smoke 会形成长期漂移。 | S1 | accepted | full profile 改成 full-only 附加 smoke。 |
| WC-F7 | ship-check 标准任务仍需降流程税，但不能丢协作、commit、Push Gate 信号。 | S2 | accepted | 分层为 Core / High-risk Addendum / Release Extension，并补回基础信号。 |
| WC-F8 | `report-write-only` 缺失会让“写报告”与“实现授权”混在一起。 | S1 | accepted | 新增 report-write-only / report-only 校验，禁止三文件和源码写入范围。 |
| WC-F9 | Knowledge Promotion 模板和 validator 的 reason 字段漂移。 | S1 | accepted | validator 同时支持 `reason / owner` 和 `reason`，并修复 none/not-needed 决策占位误判。 |
| WC-F10 | 多 reviewer 显式请求可能因字段名或 `scope` 被误判为已有预算。 | S1 | accepted | reviewer assessment 改为结构化取值，并要求真实 budget/time/token 信号。 |
| WC-F11 | full profile CI / self-check 没有强制运行 full-only smoke。 | S1 | accepted | GitHub workflow 与 source self-check 都运行 base smoke + full-only smoke。 |
| WC-F12 | role packet runtime budget 单值和 campaign manifest 默认值可能产生 false fail。 | S2 | accepted | 支持 `hard-timeout` 等规范化单值，并给 campaign manifest 模板补 runtime budget。 |
| WC-F13 | embedded local artifact path 被证据 validator 拒绝会鼓励粘贴长日志。 | S2 | accepted | evidence validator 接受可解析的本地 artifact 路径，同时继续拒绝纯命令文本。 |
| WC-F14 | `report-write-only` 只靠 denylist 会放过宽范围或非报告路径。 | S1 | accepted | validator 现在要求单个具备报告语义的 artifact 文件路径，并补宽范围反例。 |
| WC-F15 | runtime budget 子串匹配会让否定句误过。 | S2 | accepted | reviewer/campaign/packet budget 校验加入否定语义检测和反例。 |
| WC-F16 | 只读审查下 reviewer assessment 写入 progress 与“不写三文件”冲突。 | S1 | accepted | 无三文件写授权时 assessment 写最终回复或指定 report artifact；有写授权时才写 progress。 |
| WC-F17 | `Impact Scope=external-system` 没纳入 evidence strict trigger。 | S2 | accepted | standard external-system 缺 Final Evidence Ledger 现在失败。 |
| WC-F18 | full-only smoke 用通用字符串检测旧 fork 会 false pass。 | S1 | accepted | base smoke 加唯一 marker；self-check 增加 stale fork 反例。 |
| WC-F19 | root evidence 只指向 ignored `.agent-state` 会导致 clean checkout 不可复核。 | S1 | accepted | 新增 tracked evidence summary，并让 Final Evidence Ledger 指向该文件。 |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| WC-D1 | 不引入新的 runner 或第二状态源。 | 本轮问题是规则/validator 收敛，不是执行平台缺失。 |
| WC-D2 | full profile 不再维护 base smoke 副本。 | base smoke 必须保持唯一权威，full 只验证附加 hooks/planning 能力。 |
| WC-D3 | command text 不作为 PASS evidence。 | 防止“为了通过测试而写测试命令摘要”的证据过拟合。 |
| WC-D4 | 非 release+external 的多 reviewer 允许显式实验/宽范围审计，但必须有范围/预算。 | 支持有价值的多视角审查，同时避免默认 fan-out。 |
| WC-D5 | 报告写入权限单独建模为 report-write-only，不复用 implementation-authorized。 | 防止 review/audit 场景在“写报告”时误获得实现权限。 |
| WC-D6 | full profile smoke 只验证 full 增量，不复制 base smoke。 | 降低模板 fork 漂移风险，并让 base smoke 保持单一权威。 |
| WC-D7 | root 三文件引用 tracked evidence summary，不直接把 ignored `.agent-state` 作为唯一交付证据。 | 保留 raw local capture，同时保证提交/PR 后仍可复核证据链。 |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `.agents/references/workflow-details.md` | promote | updates | updated | multi-agent audit findings | high | when review-only routing or reviewer/campaign policy changes | Added pre-routing and budget semantics. |
| `.agents/skills/ship-check/SKILL.md` | promote | updates | updated | process-tax audit | high | when ship-check tiers change | Split core/high-risk/release concerns. |
| `.agents/scripts/*validators*` | promote | updates | updated | behavior eval failures and audit findings | high | when validator policy changes | Hardened deterministic checks. |
| `docs/evidence/20260611-workflow-rule-convergence.md` | promote | new | updated | final multi-agent review finding | high | when current task evidence is re-run | Tracked evidence summary prevents ignored `.agent-state` from becoming the only evidence. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| validator false-negative | validator-candidate | validator | current audit findings | behavior eval additions | implemented |
| workflow miss | eval-candidate | behavior eval | full profile fork drift | temp full install smoke | implemented |

## Reboot Facts
- Current active task is `20260611-workflow-rule-convergence`.
- No business projects were modified in this task.
- Commit / push was not performed unless the user requests it later.
