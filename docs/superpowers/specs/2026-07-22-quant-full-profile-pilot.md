# quant full profile 本地试点记录

日期：2026-07-22
状态：本地试点完成；不代表业务功能、生产环境或模型成本验证。

## 授权与边界

| 项目 | 记录 |
|---|---|
| 目标项目 | /home/lsy/quant |
| Profile | full |
| 允许验证 | git status、full runtime smoke、项目本地测试 |
| 禁止动作 | 不部署、不写生产数据、不执行远程操作、不修改业务源码、不提交或推送 |
| 回滚 owner | lsy |

本次只同步本地 workflow overlay。没有覆盖项目长期知识 references 或项目 .gitignore，也没有修改业务代码、运行时数据、部署配置或生产系统。

## 应用与回滚

执行的同步参数为：profile=full、merge-hooks、hook-preset=full、overwrite。覆盖是必要的：目标已有旧版 overlay，增量复制会留下新旧脚本混搭，不能作为有效试点。

结果：

- 复制 207 个 workflow 资产，跳过 35 项受保护或生成物。
- 5 份项目知识 references 与项目 .gitignore 保持不覆盖。
- 回滚清单有 209 个条目：197 个既有文件备份，12 个新建文件可删除。
- 最终清单：/home/lsy/quant/.agent-state/runs/apply-starter-pack_20260722T124153Z/backup-manifest.json。
- 清单 SHA-256：67616899aa0559288133b25a76e064a689c280956501f02759a947bf0422e6cc。

如需回滚，由 lsy 执行：

    bash /home/lsy/code/codex-workflow/starter-pack/scripts/apply-starter-pack.sh --rollback /home/lsy/quant/.agent-state/runs/apply-starter-pack_20260722T124153Z/backup-manifest.json

该回滚只恢复本次记录的本地 workflow 文件；清单会检查 apply 后的文件哈希，除非显式 force，不会静默覆盖后续修改。

## 验证结果

| 检查 | 结果 | 说明 |
|---|---:|---|
| active-task migration | PASS | 三文件 active task id 一致；release 严格检查通过。 |
| full runtime smoke | PASS | 新版 full overlay、hook 协议、fast preflight、指纹和 PTY 检查均通过。 |
| 项目本地测试 | PASS | python3 -m unittest scripts.tests.test_verify_project：5 tests OK。 |
| 最终 Git 状态 | clean | main...origin/main，无业务工作树改动。 |

Hook runtime 的配置状态为 degraded：项目 hooks.json 有效、项目可信、状态目录可写；Codex hooks feature flag 的运行时可见性未知。这不是 smoke 失败，但意味着本次没有把真实交互式 Codex hook 生命周期当成已验证事实。

## fast / focused / assured 对照

方法：先在旧 overlay 上各运行三次同一条本地命令；随后应用候选 full overlay，再各运行三次。使用 /usr/bin/time 记录 wall time，单位为秒，所有重复均以退出码 0 结束。

| 路径 | 命令 | baseline（3 次） | candidate（3 次） | 中位数变化 |
|---|---|---|---|---|
| fast | bash .agents/scripts/verify-workflow-smoke-fast.sh | 1.12, 1.12, 1.12 | 1.16, 1.15, 1.15 | +0.03 s（约 +2.7%） |
| focused | python3 .agents/scripts/validate-active-task-migration.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --format json | 0.52, 0.52, 0.51 | 0.52, 0.51, 0.52 | 0.00 s |
| assured | bash .agents/scripts/verify-workflow-smoke-full.sh --layer runtime-smoke | 5.80, 4.85, 4.82 | 2.09, 2.10, 2.10 | -2.75 s（约 -56.7%） |

assured 的下降来自新版 full smoke 先走有界 fast preflight，而不是重复执行旧的完整 base smoke。fast 没有成本改善，focused 持平；因此结论只能是 full runtime validation 在这个项目、这个主机、这组缓存状态下更快，不能写成整体工作流或模型 token 节省。

## 已知限制与后续触发条件

- 没有运行模型任务，没有 token、质量、返工、人工等待或 all-agent telemetry；不改变现有 selector、snapshot、skill thinning 的 retain-explicit-trial 决策。
- 该项目的根三文件很大，bounded current-task snapshot 返回 partial，未从首个有界片段提取 risk tier 或 impact scope；migration validator 仍以一致的 active id 和 release 检查通过。若后续依赖 snapshot 的完整路由字段，应先整理 active 状态的当前摘要，而不是放宽 byte 上限或把历史全文设为默认上下文。
- 本试点不验证真实业务功能、远程发布、数据链路或生产安全，只验证 overlay 安装与本地工作流契约。

## 试点决定

保留该项目当前 full overlay，且不做全局推广。下一次真实任务测量应在固定模型/配置下预注册 task route、质量判定、repair 指标和 token telemetry；若 fast 路径出现稳定回归，或真实 hook 环境可用性发生变化，应重新评估 profile/preset。
