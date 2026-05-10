# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：确定性回归硬化
- 日期：2026-05-10

## Key Findings

### Finding 1
- 来源：第三方 `/home/lsy/code/deep-research-report.md`、Gemini 独立评审和 Codex 最终判断。
- 结论：当前 workflow 不需要扩张默认流程，最值得做的是少量负向回归硬化。
- 影响：只采纳 hooks strict、Graphify no-auto-refresh、staged sensitive/runtime blocker 和现有 CI contract 扩展。
- 是否需要调整计划：是

### Finding 2
- 来源：TDD red run。
- 结论：新增 behavior eval 后，Graphify no-auto-refresh 和 hooks duplicate strict mode 失败，说明原有脚本没有把文档边界固化为行为门禁。
- 影响：需要修改 `tooling-router.py` 和 `verify-hooks-runtime.sh`。
- 是否需要调整计划：是

### Finding 3
- 来源：现有 `classify-worktree-dirty.py`。
- 结论：staged `.env` / sensitive data blocker 已有能力，缺口是缺少 workflow eval 锁定。
- 影响：只新增 deterministic fixture，不改分类器。
- 是否需要调整计划：否

### Finding 4
- 来源：与 Gemini 的分歧修正。
- 结论：external skill no-bypass 不能用 tooling-router “假 skill” 证明；tooling-router 管的是确定性工具表，不是 skill 目录执行器。
- 影响：不做伪自动化测试，继续保留 External Skill Intake 和 case-27 作为流程边界。
- 是否需要调整计划：是

### Finding 5
- 来源：仓库现状复核。
- 结论：仓库已有 `.github/workflows/workflow-contract.yml`，不是新增 CI，而是扩展现有合同测试。
- 影响：在现有 workflow 中追加 hooks strict regression step。
- 是否需要调整计划：是

### Finding 6
- 来源：业务项目同步后验证。
- 结论：3 个业务项目 workflow smoke 均通过；`kxdjd`、`kxslyy` hooks runtime healthy；`fish_asr` hooks runtime 仍为 degraded，原因是当前 Codex config 未把 `/home/lsy/fish_asr` 标记为 trusted。
- 影响：workflow 文件已同步；如需 `fish_asr` hooks runtime healthy，需要单独处理 Codex project trust，不应在本轮自动改 Codex Home。
- 是否需要调整计划：否

## Decisions

### Decision 1
- 决策内容：`verify-hooks-runtime.sh` 默认仍只诊断，strict 参数显式启用。
- 原因：真实项目可能未 trusted，例如前序 `/home/lsy/fish_asr`，默认阻断会制造不必要摩擦。
- 备选方案为什么不用：默认 fail-on-degraded 会让未配置 trust 的项目无法低成本自检。

### Decision 2
- 决策内容：`tooling-router.py --mode run` 跳过 `graphify` 工具类。
- 原因：Graphify refresh 必须通过显式脚本和用户确认，router/hook 不得自动 refresh。
- 备选方案为什么不用：只检查命令字符串容易漏掉别名或包装命令；按工具类约束更稳定。

### Decision 3
- 决策内容：不引入 YAML/CSV behavior runner。
- 原因：当前 behavior eval 仍小，shell fixture 够用；外置 runner 会增加维护层。
- 备选方案为什么不用：外置 runner 当前收益低于抽象成本。

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `starter-pack/README.md` | promote | updated | 用户确认方案 | high | hooks/eval 规则变化 | 用户接入说明同步 |
| `workflow-details.md` | promote | updated | 第三方报告 + Gemini/Codex 评审 | high | hooks/eval 规则变化 | 记录 strict 参数和 behavior eval 覆盖 |
| `codex_multi_project_final_total_v5.md` | promote | updated | 方案文档同步 | high | 总方案说明变化 | 保持项目介绍文件一致 |
| `case-28-runtime-state-and-hooks.md` | promote | updated | behavior hardening | high | hooks runtime 规则变化 | 覆盖 strict mode |
| `case-29-workflow-behavior-evals.md` | promote | updated | behavior hardening | high | eval 覆盖面变化 | 覆盖新增负向回归 |

## Errors / Failed Attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-10 | 新增 eval 后运行 workflow eval | 预期失败：Graphify no-auto-refresh 与 hooks strict 未实现 | 补 router 禁止 run-only class 和 hooks strict 参数 |
| 2026-05-10 | base smoke 检查 `graphify-run-disabled` 字符串 | 失败：实现使用通用 `RUN_DISABLED_TOOL_CLASSES` | 改为检查通用 disabled class |

## Reboot Facts
- 当前阶段：completed。
- 已完成：脚本实现、behavior eval、base/full smoke、starter contract、CI contract 更新、文档同步、提交推送和业务项目同步。
- 验证：base eval、base smoke、starter contract、full profile smoke、hooks strict direct regression、diff check、dirty classifier、3 个业务项目 smoke/hooks 诊断已完成。
- 未完成：`fish_asr` hooks runtime 仍为 degraded，需单独信任项目后才会 healthy。
- 下一步：按用户决定是否处理 `fish_asr` project trust。
