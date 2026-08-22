# Keep Structural Index Maintenance Explicit

Status: accepted
Superseded by: none

## Problem

Graphify / CodeGraph 能先收敛文件与调用链范围，但索引会随未提交编辑、checkout、rebase、merge 和 rewrite 变旧。用 git hook 自动维护只能覆盖部分状态变化；补齐 freshness 会扩张成 hook 网，并容易制造“索引已自动保持新鲜”的错误信心。

## Decision

Structural Index 保持可选、显式和证据受限：已有 fresh 索引可只读查询；Graphify 刷新先 `--dry-run`，只有明确授权后才执行；stale 状态必须暴露。不得加入自动 rebuild、watch、refresh 或 index hooks，也不得仅凭空查询结果缩小测试或 release 范围。

当前行为权威仍是项目 [`AGENTS.md`](../../starter-pack/project/AGENTS.md) 与 [`tooling-safety.md`](../../starter-pack/project/.agents/references/workflow/tooling-safety.md)。

## Alternatives considered

- post-commit / post-checkout 自动刷新：提升便利性，但漏掉未提交编辑、rebase、amend、merge 等主要 freshness 变化。
- 建立覆盖 post-rewrite / post-merge 等事件的完整 hook 网：覆盖更广，但新增安装、顺序、失败恢复、跨平台和性能维护面。
- 默认禁用图谱：消除漂移风险，也放弃跨模块任务中已存在的显式只读定位价值。

## Consequences

使用者可能忘记刷新，代价由 stale 标记和回退源码搜索显式呈现；正确性不依赖后台 hook。图谱收益仍可通过显式 query / trial 获得，但任何结论必须回到源码、测试或 fresh metadata 确认。
