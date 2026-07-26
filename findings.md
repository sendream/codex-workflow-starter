# Findings

## Active Findings

| id | finding | implication |
|---|---|---|
| H-F1 | Public Test 可读取同一 `episode_root` 下的 Hidden Oracle、Runner-private 和 Canary 环境变量。 | v1 目录与 `chmod` 不是安全边界；Phase 1B 保持阻断。 |
| H-F2 | 负向复现中，0/8 Task 合格且 Critical Mutation 全未杀死，仍得到 valid Attestation 和成功 rebuild。 | `instrument-pass` 与硬编码 Gate status 必须删除；Verifier 必须重算业务 Predicate。 |
| H-F3 | `TaskSpec` 同时定义 Task、Arm 实现、Public/Hidden Test、Harness 和机制，Evidence 又来自 scripted events。 | v1 只支持 generated-fixture conformance，不支持独立 Instrument Validity。 |
| H-F4 | 90 个既有测试全部通过仍未发现 H-F1/H-F2。 | 新测试必须验证真实隔离和语义拒绝，不能只验证摘要或固定标签。 |
| H-F5 | `/usr/bin/bwrap` 在当前 WSL2 主机可用，最小 namespace 自检退出码为 0。 | 可在不安装软件的前提下建立 Phase 1A 实验隔离；缺失时必须 fail-closed。 |
| H-F6 | Hidden Test 与 Candidate 代码在同一解释器/namespace 中执行，即使 Agent 阶段先退出，Candidate 仍可能读取测试源码。 | Hidden Case/Expected 必须留在 Host Grader，Candidate 只接收调用输入并返回结果。 |
| H-F7 | 单纯把同一生成器拆成多个文件不会形成独立性。 | 本轮只声称 I1 独立实现路径；I2 仍需第三方审阅。 |
| H-F8 | 以固定行数约束 Runner 缺乏构念依据。 | 规模治理改用 TCB、generated diff fan-out、重复真值和审阅面。 |

## Decisions

| decision | rationale |
|---|---|
| 新 generation 使用 `ghb-calibration-v2` | Runner、Oracle、Gate 与 Mutation 语义均变化，不能与 v1 合并。 |
| Phase 1A 使用 `bwrap` fail-closed | 当前路径不披露与权限位不足以隔离真实 Agent/Candidate。 |
| 不实现通用容器或安全平台 | 本轮只需要一个本地确定性实验边界。 |
| Independent Oracle 先达到 I1 | 可机械验证独立代码路径；第三方复核后才可能达到 I2。 |
| 保留 Phase 1B blocked | 用户只授权零模型整改，且外部 Oracle 复核尚未完成。 |
| 不创建分支/worktree或子 Agent | 仓库规则未授权前两项；当前任务未要求委派。 |

## Remaining Risks

- `bwrap` 是 Linux/WSL2 前置条件，后续跨平台适配不在本轮范围。
- 独立代码路径仍由同一项目提交，不能替代独立人工复核。
- 代码型 Hidden Oracle 的窄调用协议需要防止 Candidate 通过进程、文件或输出通道逃逸。
- Attestation Verifier 若共享过多 Runner 高层逻辑，仍可能产生共同模式故障。
- Fixture 压缩必须在行为修复之后进行，避免同时改变过多变量。

## Historical Record

- Phase 0–1A v1 的完整计划、发现和进度已归档在 `.agents/tasks/20260725-generic-harness-benchmark-design/`。
- 当前权威 Hardening 规格：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`。
