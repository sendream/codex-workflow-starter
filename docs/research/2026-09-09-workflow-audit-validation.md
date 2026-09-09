# 日常工作流修复验证与本地测量

基线为 `070c71b`；修复分支为 `codex/workflow-audit-repairs-20260909`。

本次范围为回滚预览、项目工具清单保护、安装/审计合同、目录链接边界、Hooks 配置诊断、普通审查路由和默认安装后的 profile smoke。Screen40 与真实模型实验不在范围内。

## 验证状态

日常修复已完成，独立 Standards/Spec 复核均无未关闭发现。

| 检查 | 结果与范围 |
|---|---|
| Windows 基线反向重放 | 对 070c71b 运行同一组 8 个用例：16 个预期断言失败、0 运行错误；证明回归捕获原问题 |
| Windows 修复后验证 | 8 项安装/回滚/目录链接/Hooks/路由测试通过；2 项既有 linked-worktree 安装/回滚与 exclude 测试通过；非法别名增补后 Hooks/路由再次通过 |
| Linux base 与行为合同 | 源仓包合同、source-layout smoke、默认 installed-base smoke、行为 runner 与 169 项 harness 合同通过 |
| 正负向 eval | 正向 `run-workflow-evals.sh` 通过；移除必需 case 后返回非零，反向检查通过 |
| 新增源码回归 | `python3 starter-pack/tests/test_workflow_audit_repairs.py -v`：11/11 通过，包括两个实际安装的 optional profile smoke |
| full 与根状态 | `verify-workflow-self-check.sh --full --root-state` 通过；full 安装后 smoke、旧 full smoke 拒绝检查、根任务状态与归档检查通过 |
| 最终包合同与语法 | Windows `verify-starter-pack-contract.sh` 通过；改动的 Python AST、Shell `-n` 与 `git diff --check` 通过 |
| 独立复核 | Standards / Spec 各自复核，发现均已关闭；备份 Junction、非法旧别名和 Windows linked-worktree 使用相同 fixture 复测通过 |

`--all` 在完成现有行为测试后，由新增 profile 回归发现固定 `/tmp/markitdown-*` 日志的跨用户冲突；已改为每次独立的临时输出和错误文件。最后按改动范围重跑 11 项回归及 full/root-state wrapper，没有再重复未受该 profile 日志修改影响的 169 项合同。因此这里报告分层检查通过，不把早期失败的整次 `--all` 改写为通过。

Linux 环境是完整 Git 历史的隔离副本、Python 3.11.6、经官方 SHA256 校验的临时 Node 22.23.2，测试以非 root 用户执行。Windows 使用 Git Bash 与 Python 3.14。首次环境问题（浅历史、tar 执行位、root 绕过权限探针、Windows 临时目录清理）保留在工作记录中，后续对应检查已经重跑。

完整自检依赖历史 Git 对象，Linux CI checkout 同步设置为 `fetch-depth: 0`。修复提交 `d8c716d` 已同步到 GitHub；[CI run 34318555620](https://github.com/sendream/codex-workflow-starter/actions/runs/34318555620) 的 Linux/macOS jobs 均未启动，annotation 报告账户付款或 spending limit 限制。因此远端 CI 未完成验证，此处的 PASS 来自上述隔离环境，macOS 未实测。

## 修复前后相同输入

| 输入 | CLI 中位数：修复前→后 | 建议 Gate 数 | 建议状态确认数 | 预测读取 Token 估算 |
|---|---|---|---|---|
| 普通 README 审查 | 73.363→72.820 ms | 3→2，去掉误选的 Role Reviewer | 1→0 | 10,382→10,382 |
| 显式要求 Role Reviewer | 76.217→75.929 ms | 3→3，保留显式路径 | 1→0 | 10,382→10,382 |
| fast 文档拼写修正 | 73.124→75.502 ms | 0→0 | 0→0 | 1,988→1,988 |

**已测收益是正确性与建议流程简化。** 这些毫秒差异不足以宣称加速；Token 估算没有降低，也没有实际模型账单。上述 Gate/确认项是 selector 报告中的建议，不是已经执行的代理或用户弹窗次数。

## 候选安装负担

| 安装选择 | 文件数 | 字节 | Hook handlers | 本次单次安装秒数 |
|---|---:|---:|---:|---:|
| base | 116 | 1,221,436 | 0 | 9.982 |
| full overlay + assist preset | 126 | 1,295,499 | 2 | 10.424 |
| full overlay + full preset | 126 | 1,297,010 | 7 | 9.168 |
| source-assurance（无 full） | 201 | 2,809,513 | 0 | 14.099 |

assist 与 full 使用同一 overlay，主要区别在 Hook 启用范围；本次不是两套不同执行器的效果比赛。每种安装只计时一次，不能据此判断 full 比 assist 更快。文件数和字节排除 `.agent-state` 的运行历史。

日常优先 base；需要会话提示与窄 Bash 保护时选 assist，需要额外中途/结束保护时选 full。source-assurance 用于明确需要完整 eval 的环境。该建议综合组件负担与[论文对比](2026-09-09-coding-workflow-paper-comparison.md)，尚未通过用户上手时间实验或模型任务 A/B 验证。

## 方法

[测量脚本](measure-workflow-audit.py)对同一基线和候选的 CLI 做交错配对测量，每个输入预热一次、重复 11 次；记录中位数和所有样本。只测子进程墙钟时间，不代表 agent 完整任务耗时。

安装比较排除每次运行的备份历史，仅统计实际安装文件、字节和 Hooks handler 数。安装时间各仅一个样本，不用于宣称加速比。selector 的 token 字段是启发式估算，不是实际 API usage。

[原始 JSON](2026-09-09-workflow-audit-measurements.json)包含全部样本、基线提交及候选代码 SHA256。测量期间未运行其他本任务测试；服务器不是专用性能实验机，系统噪声仍存在。

复现命令（两个目录分别为基线和候选仓库）：

```bash
python3 docs/research/measure-workflow-audit.py \
  --before /path/to/baseline --after /path/to/candidate \
  --out /path/to/results.json --repeats 11
```

额外模型基准调用为 0；本次 Codex 对话用量不在测量范围。未实测补丁成功率、端到端任务耗时或美元费用；Hooks 的实际会话执行与真实文档转换/浏览器回归也不由这些 smoke 结果证明。
