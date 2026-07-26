# Task Plan

## Active Task

- Task id：`20260726-harness-phase1a-hardening`
- 用户目标：修复 Phase 0–1A 红队发现的隔离、Attestation 自证和同源 Oracle 问题。
- 当前状态：`design_review`
- 当前阶段：Hardening 规格已写，尚未开始实现。
- 历史 Task 0–12：见 `.agents/tasks/20260725-generic-harness-benchmark-design/`。

## Authorization

- 允许修改：`experiments/generic-harness-benchmark/`、Hardening 规格/计划、根三文件和本实验运行工件。
- 允许依赖：主机已有 `/usr/bin/bwrap`，仅作为实验 Runner 的 fail-closed 运行时。
- 允许提交与推送：整改、零模型复验和第三方复审材料。
- 禁止：Phase 1B、模型调用、starter-pack、业务项目、Codex Home、部署、生产写入、数据库和在线自进化。
- 分支/Worktree：未授权创建；继续使用当前 `main` 工作区。

## Requirements

| id | requirement | acceptance |
|---|---|---|
| H1 | Agent/Public 与 Hidden/Runner-private 形成真实文件系统隔离。 | 对抗代码无法读取 Hidden、Canary、宿主仓库或其他 Episode；后台后代无法跨阶段存活。 |
| H2 | Gate 与 Attestation 不得循环自证。 | Gate 状态由原始 Artifact 机械派生；false Gate、缺失 Episode、未杀死 Mutation 均不能获得 valid Bundle。 |
| H3 | Critical Task 引入独立对抗 Oracle。 | `K-O04/K-C02/K-C03/K-C04` 使用不导入生成器的 literal/vector Oracle，并分栏报告。 |
| H4 | 旧结果不与新测量语义混合。 | 使用 `ghb-calibration-v2` 和新 state root；v1 只保留历史。 |
| H5 | 主张保持克制。 | 外部复核前 `m0_independent_established=false`，`phase1b_readiness=blocked`。 |
| H6 | 保持低流程税。 | 不新增 Schema、数据库、平台服务、Evolver 或 Phase 1B 实现。 |

## Execution Gates

1. 书面规格复核。
2. 使用 `superpowers:writing-plans` 生成 TDD 实施计划。
3. Attestation 红测 → 最小修复 → 复验。
4. Sandbox 红测 → 最小修复 → 复验。
5. Independent Oracle 红测 → 最小修复 → 复验。
6. 运行全部单测和 `ghb-calibration-v2` Phase 1A。
7. 提交、推送并停止，等待第三方复核。

## Authority

- Hardening 设计：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- Phase 0–2 科学合同：`docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md`
- Evidence 语义：`docs/superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md`
- v1 实施计划：`docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`

## Next Action

用户复核 Hardening 书面规格；通过后编写实施计划，不直接进入代码。
