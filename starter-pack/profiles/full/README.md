# Full Profile

`profiles/full` 是在基础 starter pack 之上叠加的完整项目工作流 profile。

适用场景：
- 中大型项目
- 需要长期三文件 handoff
- 需要 repo-local hooks 自动维护 planning 摘要、三文件同步提醒、验证提醒和完成度检查
- 需要 repo-local hooks 自动补跑 fast workflow smoke
- 需要 Structural Index / Graphify / CodeGraph 受控入口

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
- full profile 不覆盖 base 的 `.agents/scripts/verify-workflow-smoke.sh`；只新增 `.agents/scripts/verify-workflow-smoke-full.sh` 作为 full-only 附加检查
- full profile 不会覆盖目标项目原本已经存在的文件，除非显式传 `--overwrite`
- 已有旧 full profile 项目如果保留 fork 版 `.agents/scripts/verify-workflow-smoke.sh`，普通 re-apply 可能因目标文件已存在而跳过 base smoke 覆盖；同步时使用 `--overwrite` 或先移除旧 fork。`verify-workflow-smoke-full.sh` 会检查 base smoke 是否包含 `base-authoritative-smoke-20260611` 标记，避免静默沿用旧 fork。
- full profile 默认假设目标项目本身就是 git 仓库，因为 repo-local hook 命令会从 git root 解析
- Structural Index / Graphify / CodeGraph 不会接入 hooks 自动生成图谱或索引
- hooks 会启用 `SessionStart`、`UserPromptSubmit`、窄 `PreToolUse Bash`、`PostToolUse Bash` 和 `Stop`
- hooks 只输出空内容或合法 JSON，不输出普通 stdout
- repo-local hook 命令从 git root 解析，不依赖 session `cwd`
- `SessionStart` / `UserPromptSubmit` 只输出 active plan 摘要，不输出三文件全文
- `UserPromptSubmit` 摘要会提醒：改动文件或验证方式变化后，要同步 `progress.md`；阶段或范围变化先更新 `task_plan.md`
- 窄 `PreToolUse Bash` 只运行 sensitive guard，默认 warning；strict flag 或 `CODEX_SENSITIVE_GUARD_STRICT=1` 启用后才事前阻断
- `PostToolUse Bash` 会提醒记录验证命令、结果和结论
- `Stop` 会做 Graphify stale 标记、必要时补跑 fast workflow smoke，并检查 `task_plan.md` 完成度；不会自动 refresh Graphify，也不会自动启动 CodeGraph watch / indexing
- Stop hook 默认是 soft gate：未完成计划只返回 warning `systemMessage`，不阻断长期开发会话退出
- 只有创建 `.agent-state/flags/planning-strict-stop.enabled` 或设置 `CODEX_PLANNING_STRICT_STOP=1` 时，Stop hook 才会对未完成计划返回 `decision:block`；旧 `.agents/state/planning-strict-stop.enabled` 只做兼容读取
- session-catchup 默认不读取历史会话；只有创建 `.agent-state/flags/planning-session-catchup.enabled` 或设置 `CODEX_PLANNING_CATCHUP=1` 时才扫描当前项目的 `~/.codex/sessions`；旧 `.agents/state/planning-session-catchup.enabled` 只做兼容读取
- full-only smoke 会先调用 base `.agents/scripts/verify-workflow-smoke.sh`，再检查 hooks、planning 自动化和 full profile 保留的 workflow 规则；Stop hook 使用 `.agents/scripts/verify-workflow-smoke-fast.sh`，真实 LLM 行为仍需人工抽样或专用 harness

常用命令：

```bash
.agents/scripts/planning-status.sh
.agents/scripts/planning-check-complete.sh
```
