# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：执行硬化 + Graphify Decision 终版优化
- 日期：2026-05-06

## Key Findings

### Finding 1
- 来源：真实项目复杂任务压测复盘
- 结论：现有 Phase Change Gate 有规则，但 Design Re-gate 的触发场景还不够显式，容易在“验收/排障转代码修复”时漏重判。
- 影响：在 `AGENTS.md`、模板和 eval 中补 Design Re-gate。
- 是否需要调整计划：是

### Finding 2
- 来源：release / external-system 任务收口复盘
- 结论：release 不能只按普通 local checklist 收口；但强制外部 reviewer 会增加流程税。
- 影响：新增本地 S0/S1 Release Red-team，不强制 Gemini / 外部 reviewer。
- 是否需要调整计划：是

### Finding 3
- 来源：业务项目 dirty classifier 输出
- 结论：`.env*`、Redis/DB/Weaviate runtime data、dump、HAR、trace、大文件混入 staged diff 是 push S0 风险。
- 影响：增强 Push Gate 和 `classify-worktree-dirty.py --staged-only`。
- 是否需要调整计划：是

### Finding 4
- 来源：验收矩阵和补充脚本口径分散问题
- 结论：最终交付需要唯一 evidence ledger，否则容易出现 Matrix、脚本、人工 QA 和 waiver 互相矛盾。
- 影响：新增 `Final Evidence Ledger`。
- 是否需要调整计划：是

### Finding 5
- 来源：临时脚本作为交付证据不可复现
- 结论：`.codex-tmp` 或临时脚本如果不捕获 command / sha256 / output artifact，后续无法审计。
- 影响：新增 `Verification Script Capture` 和 `capture-run-script.sh`。
- 是否需要调整计划：是

### Finding 6
- 来源：Graphify 使用边界复核
- 结论：Graphify 方向正确，但缺少“是否适用”的轻量决策层。
- 影响：新增 `none / query-existing / refresh-dry-run / refresh-and-query` 四模式，禁止 router/hook 自动 refresh。
- 是否需要调整计划：是

### Finding 7
- 来源：旧 `.agents/runs` 体积污染复盘
- 结论：legacy runs 需要维护 lane，但不能进入默认任务流程，也不能自动删除 evidence。
- 影响：新增 `archive-legacy-runs.sh` dry-run / manifest / archive。
- 是否需要调整计划：是

## Decisions

### Decision 1
- 决策内容：执行硬化只在风险点触发。
- 原因：普通开发要低流程税，release/push/证据/Graphify refresh 才需要硬边界。
- 备选方案为什么不用：所有任务强制 full brainstorming/TDD 或外部 reviewer 会拖慢长期开发。

### Decision 2
- 决策内容：Graphify 只补 Decision，不自动启用。
- 原因：中大型项目需要结构定位工具，但默认图谱会污染上下文和产物。
- 备选方案为什么不用：中等以上任务强制 Graphify 会造成负收益。

### Decision 3
- 决策内容：Legacy Runs Hygiene 做维护脚本，不做默认流程。
- 原因：旧 evidence 有审计价值，不能自动删；维护能力应显式触发。
- 备选方案为什么不用：默认归档可能误移当前任务证据。

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `starter-pack/README.md` | promote | updated | 终版意见 | high | Graphify / release gate 规则变化 | 同步用户可读方案 |
| `codex_multi_project_final_total_v5.md` | promote | updated | 终版意见 | high | 工作流设计变化 | 同步总方案 |
| `workflow-details.md` | promote | updated | 真实项目复盘 | high | 复杂任务收口规则变化 | 承载细则 |
| `tooling-map.md` | promote | updated | Graphify 复核 | high | 工具边界变化 | 记录 Graphify plan/validate 边界 |
| `common-pitfalls.md` | promote | updated | 真实项目复盘 | high | 遇到同类污染 | 记录 Graphify 和 runtime data 坑 |

## Errors / Failed Attempts

### Error 1
- 时间：2026-05-06
- 操作：full profile 临时初始化
- 现象：`apply-starter-pack.sh` 拒绝旧参数 `--target`
- 原因判断：脚本当前参数为 `--project-dir`
- 结论：改用 `--project-dir` 后 full profile smoke 通过
- 尝试次数：1
- 下一次必须改变的内容：命令
- 后续避免方式：按脚本 `--help` 输出使用当前参数

## Reboot facts
- 当前阶段：已完成。
- 已完成：主体改动、状态文件同步、base smoke、workflow eval、starter contract、full profile smoke、diff check。
- 已提交：`a30018d chore: harden workflow gates and graphify decisions`，已推送到 `origin/main`。
- 已同步：Codex Home、`/mnt/c/Users/admin/Desktop/kaifa/kxdjd`、`/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`。
- 同步验证：两个业务项目 workflow smoke 通过，hooks runtime 均为 `healthy`。
- 未完成：业务项目内 workflow 文件是否提交到各自业务仓库；需在业务项目单独决策。
- 下一步：none。
