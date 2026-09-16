# Full Profile

`profiles/full` 是在基础 starter pack 之上叠加的完整项目工作流 profile。

`full` 不是按项目大小自动推荐的默认。先使用 base；需要 repo-local hooks 时再叠加 full overlay。新安装默认 `assist` preset（SessionStart + 窄 Bash guard）。只有在目标项目已测量并接受额外 hook 事件、Stop 成本和软门行为时，才显式选择 `--hook-preset full`。

适用场景：
- 需要长期三文件 handoff，且团队接受完整的 prompt/post-bash/Stop 提醒（`--hook-preset full`）
- 需要 repo-local hooks 自动维护 planning 摘要、验证提醒和完成度检查（`--hook-preset full`）
- 需要在 hook-critical workflow asset 变化时补跑 fast workflow smoke（`--hook-preset full`）
- 需要 Structural Index / Graphify / CodeGraph 的受控入口，但不需要自动生成或索引

新安装默认 assist：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full
```

如果目标已有 hooks.json，再加 `--merge-hooks`。需要完整事件集时：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full \
  --hook-preset full \
  --merge-hooks
```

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
- hooks 默认启用 `SessionStart` 和窄 `PreToolUse Bash`（assist）。`--hook-preset full` 才打开 `UserPromptSubmit`、`PreToolUse apply_patch`、对应的 `PostToolUse` 和 `Stop`
- hook manifest 为每个 full event 声明时间、输出和失败语义预算；dispatcher 记录 preset 与 report-only 成本字段，但不记录原始 prompt、命令或 payload
- hooks 只输出空内容或合法 JSON，不输出普通 stdout
- repo-local hook 命令从 git root 解析，不依赖 session `cwd`
- `SessionStart` / `UserPromptSubmit` 只输出 active plan 摘要，不输出三文件全文
- `UserPromptSubmit` 摘要会提醒：改动文件或验证方式变化后，要同步 `progress.md`；阶段或范围变化先更新 `task_plan.md`
- 窄 `PreToolUse Bash` 只运行 sensitive guard，默认 warning；strict flag 或 `CODEX_SENSITIVE_GUARD_STRICT=1` 启用后才事前阻断
- 窄 `PreToolUse apply_patch` 复用同一 strict flag：敏感路径默认 warning，Git managed state / 私钥实体 hardline 与显式 `review-only` / `plan-only` / `revoked` 授权边界会 block。它只覆盖官方主要编辑工具；旧 runtime 不发 `apply_patch` hook 时 fail-open，事后 authorization validator 仍是权威兜底
- `PostToolUse Bash` 会提醒记录验证命令、结果和结论
- full preset 的 `PostToolUse Bash` / `apply_patch` 维护不含原始 command、patch、prompt 或输出的有界 trajectory 窗口：同命令同 cwd 连续失败 3 次，或同文件同 turn 成功编辑 5 次且没有成功的已声明 / 保守内置验证命令时，只注入换策略 / 运行验证提醒。SessionStart、UserPromptSubmit 与 hook gap 会清窗；该提醒不产生 PASS、授权或交付证据
- `Stop` 先比较有上限的 hook-critical asset fingerprint；只有 hook runtime / Graphify stale 依赖变更或已有 dirty flag 时，才做 Graphify stale 标记并补跑 fast workflow smoke。skills、templates、evals 等广义 workflow 变更走显式验证或 explicit dirty event，干净 Stop 不扫描业务 source roots；不会自动 refresh Graphify，也不会自动启动 CodeGraph watch / indexing
- Stop hook 默认是 soft gate：未完成计划只返回 warning `systemMessage`，不阻断长期开发会话退出
- 只有创建 `.agent-state/flags/planning-strict-stop.enabled` 或设置 `CODEX_PLANNING_STRICT_STOP=1` 时，Stop hook 才会对未完成计划返回 `decision:block`；旧 `.agents/state/planning-strict-stop.enabled` 只做兼容读取
- session-catchup 默认不读取历史会话；只有创建 `.agent-state/flags/planning-session-catchup.enabled` 或设置 `CODEX_PLANNING_CATCHUP=1` 时才扫描当前项目的 `~/.codex/sessions`；旧 `.agents/state/planning-session-catchup.enabled` 只做兼容读取
- full-only smoke 先运行有界 installation preflight（`.agents/scripts/verify-workflow-smoke-fast.sh`），再检查 hooks、planning 自动化和 full profile 保留的 runtime 规则；完整静态 package contract 由 base smoke 单独拥有。Stop hook 使用同一 fast smoke，真实 LLM 行为仍需人工抽样或专用 harness。安装 full overlay 不等于必须长期启用 full preset。

常用命令：

```bash
.agents/scripts/planning-status.sh
.agents/scripts/planning-check-complete.sh
```
