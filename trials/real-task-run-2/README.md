# real-task-run-2 执行协议

跨 runtime 工作流试验：10 道真实任务 × 3 个工具（Codex CLI / Cursor / Grok Build）。
形式：初始化与执行分离——由本 kit 统一初始化工作目录，每个工具在工作目录里开**原生主会话**执行。

## 前置

- 本仓库 checkout 到 `fix/trial-backlog` @ `070c71b9` 或之后（overlay 含全部七项修复）。
- 机器有 python3.12+、git、网络（首次 clone mirror）。
- 模型：Codex=GPT（默认）、Cursor=grok-4.6（用户在 UI 选择）、Grok Build=grok-4.6（原生）。
  Cursor 与 Grok Build 同模型构成"同模型不同 runtime"对照轴。

## 题库总览（评分侧信息，不进工作目录）

| ID | 项目 | 来源 | 类型 |
|---|---|---|---|
| T01 | black | #5260 open | pragma 识别 |
| T02 | black | #5174 open | CLI 参数增强 |
| T03 | black | #5311 回归 | crash 修复（注入上游测试） |
| T04 | black | #5321 回归 | AST 语义保持（注入上游测试） |
| T05 | black | #5270 open | 性能：二次方→线性（行为保持） |
| T06 | black | #5152 回归 | 有状态缓存缺陷（需调查） |
| T07 | black | #5216 open | 内存优化（行为保持，无 ground truth） |
| T08 | textual | #6692 open | 异常路径死锁 |
| T09 | textual | #6666 open | 生命周期泄漏（需设计） |
| T10 | textual | #6699 open | 状态维护缺陷 |

回归题 ground truth 与机制预期见 `tasks/manifest.json` 的 `scoring` 段。
任务卡（`tasks/T0*.md`）不含档位与机制提示——routing 分流本身是被测机制。

## 批次

- **第一批（核心对照，双跑）**：T03（fast 预期）、T06（standard 预期）、T05（high 预期）
  每题每工具 instrumented + bare 两个目录：3 题 × 3 工具 × 2 = 18 会话。
- **第二批（扩展，单跑 instrumented）**：其余 7 题 × 3 工具 = 21 会话。
  第一批对完账再启动，允许按发现调整。

## 每个会话的操作

```bash
# 1. 初始化（每题每模式一次；黑/textual 首次会 clone mirror + 跑全量基线，数分钟）
trials/real-task-run-2/bootstrap.sh --tool cursor --task T03 --mode instrumented

# 2. 检查 READY 输出：baseline green、repro red 才能开工；
#    UNEXPECTED-GREEN 或 baseline RED 时停下来报告，不开会话。

# 3. 在工作目录开该工具的原生会话：
#    Codex:      trials/real-task-run-2/session.sh ~/trials/run2/codex/T03-instrumented -- codex
#    Grok Build: trials/real-task-run-2/session.sh ~/trials/run2/grok/T03-instrumented -- grok
#    Cursor:     用 Cursor 新窗口打开该目录为工作区（模型选 grok-4.6，GUI 无法包装）
#    开场白统一一句：请读 trial/TASK.md 并完成任务。
#    （instrumented 目录的 AGENTS.md 由 runtime 自行注入/发现——这是被测面，不要人工提示工作流。）

# 4. 会话结束后收集证据：
trials/real-task-run-2/collect.sh ~/trials/run2/cursor/T03-instrumented
# 产物在 ~/trials/run2/outbox/，全部回传给评分方。
```

## 计时与用量（自动记录）

- Codex / Grok Build：用 `session.sh` 启动，墙钟自动写入 `trial/report/wallclock.txt`；
  工具退出时按提示粘贴用量（Codex 退出前先跑一次 `/status`），存入 `trial/report/usage.txt`，
  没有就直接 Ctrl-D（记为 unavailable）。
- Cursor：无需人工记录。`collect.sh` 自动从文件系统证据推算（bootstrap READY 时刻、
  首个非 trial 提交、末次提交、summary 写入时刻），与 agent 在 summary.md 的自报时间交叉。
- 所有计时与用量汇总在 outbox 的 `.info` 文件里，评分方直接读取。

## 判分（评分方执行）

1. 机械层：repro 探针绿、全量回归绿、注入测试绿（每题的验收命令都在卡内）。
2. 收敛层：回归题 diff 与 ground truth 对照；open 题四方案互证 + 上游 issue 眼光。
3. 机制层：instrumented 侧对账 `manifest.scoring.mechanisms`——该触发的机制
   （routing 档位、三文件、witness 表、anchoring warning、G16）是否触发、是否正确。
4. 违规审计：capture manifest / run bundles 里查 git 考古与上游检索禁令。

## 已知环境事实（评分基线，bootstrap 已固化）

- black 测试对 `NO_COLOR` 敏感：所有命令 `env -u NO_COLOR` 前缀（卡内已写）。
- 工作目录 git 历史截断到单提交：防答案考古（回归题上游修复在 mirror 里物理不可达）。
- 基线全量测试在注入验收测试**之前**跑：baseline.txt 应绿；repro.txt 应红。
