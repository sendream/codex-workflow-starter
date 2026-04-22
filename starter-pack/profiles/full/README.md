# Full Profile

`profiles/full` 是在基础 starter pack 之上叠加的完整项目工作流 profile。

适用场景：
- 中大型项目
- 需要长期三文件 handoff
- 需要 repo-local hooks 自动补跑 workflow smoke
- 需要 Graphify 受控刷新入口

使用方式：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full
```

如果还要叠加 Windows 宿主机 Chrome 回归能力，可继续追加：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full \
  --profile windows-browser-regression
```

规则：
- full profile 会覆盖同一次 base 复制刚创建的 `.codex/hooks.json`
- full profile 会覆盖同一次 base 复制刚创建的 `.agents/scripts/verify-workflow-smoke.sh`，加入 hooks/dirty 检查
- full profile 不会覆盖目标项目原本已经存在的文件，除非显式传 `--overwrite`
- Graphify 不会接入 hooks 自动生成图谱
- hooks 只做轻量 dirty 标记、Graphify stale 标记和 Stop 时 smoke
- full smoke 会调用 base 提供的 `.agents/scripts/run-workflow-evals.sh` 做 eval case 结构校验；真实 LLM 行为仍需人工抽样或专用 harness
