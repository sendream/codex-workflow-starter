# Codex Workflow Starter Pack

这是一套面向多项目的 Codex 工作流骨架，用来提供项目级规则入口、长期知识目录、复杂任务状态模板和可选自动化。

它不包含业务代码、业务模块事实，也不默认生成 Structural Index / Graphify / CodeGraph 产物。

本 README 只负责接入、升级、profile 选择和诊断导航，不是运行时规则源。复制到项目后，以项目根 [AGENTS.md](project/AGENTS.md) 作为顶层路由和冲突裁决入口。

## 目录说明

```text
starter-pack/
├─ global/
│  └─ AGENTS.md
├─ project/
│  ├─ AGENTS.md
│  ├─ code_review.md
│  ├─ .codex/hooks.json
│  ├─ .agent-state/
│  └─ .agents/
│     ├─ references/
│     │  ├─ workflow/
│     │  ├─ project-conventions.md
│     │  ├─ architecture-notes.md
│     │  ├─ common-pitfalls.md
│     │  ├─ requirements-index.md
│     │  ├─ feature-index.md
│     │  ├─ tooling-map.md
│     │  └─ validator-map.md
│     ├─ skills/
│     ├─ templates/
│     ├─ tasks/
│     ├─ scripts/
│     └─ evals/
├─ profiles/
│  ├─ full/
│  ├─ document-ingestion/
│  └─ windows-browser-regression/
├─ workflow.manifest.yaml
└─ scripts/
   ├─ apply-starter-pack.sh
   ├─ workflow-sync-audit.py
   ├─ render-hooks.py
   └─ merge-hooks.py
```

## 规则与能力导航

README 不复述 Gate trigger、风险档位、reviewer 启动条件、验证字段或 closeout 规则。需要这些信息时读取对应 owner：

| 主题 | 权威入口 |
|---|---|
| 顶层任务分流、Gate registry、强路由和冲突裁决 | [project/AGENTS.md](project/AGENTS.md) |
| Gate trigger、否决条件和 closeout | [Gate Cards](project/.agents/references/workflow/gate-cards.md) |
| 计划、clarification、scope、迁移和 behavior contract | [routing-planning](project/.agents/references/workflow/routing-planning.md) |
| 上下文选择、冷启动知识、handoff 和 runtime state | [context-memory](project/.agents/references/workflow/context-memory.md) |
| reviewer 授权、Policy-Auto 和 human decision | [reviewer-governance](project/.agents/references/workflow/reviewer-governance.md) |
| 测试策略、证据、waiver、trace 和 release source | [verification-evidence](project/.agents/references/workflow/verification-evidence.md) |
| defect、known-bad path、环境债务、dirty tree 和交付清理 | [lifecycle-recovery](project/.agents/references/workflow/lifecycle-recovery.md) |
| 外部 skill / tool、敏感边界、hooks 和 Structural Index | [tooling-safety](project/.agents/references/workflow/tooling-safety.md) |
| workflow 实验、反馈闭环和 local skill promotion | [evolution-experiments](project/.agents/references/workflow/evolution-experiments.md) |
| 本地 review 执行清单 | [project/code_review.md](project/code_review.md) |
| 工具库存、状态和阻断策略 | [tooling-map](project/.agents/references/tooling-map.md) |
| validator、eval profile 和 scenario 索引 | [validator-map](project/.agents/references/validator-map.md) |
| 首次接入操作辅助 | [project-bootstrap-checklist](project/.agents/templates/project-bootstrap-checklist.md) |

`project-bootstrap-checklist.md` 是操作清单，不替代 `AGENTS.md` 或 Gate Cards；实际可运行命令还要以 `.agents/install-contract` 为准。

## 选择安装合同和 profile

| 选择 | 适用场景 | 安装结果 |
|---|---|---|
| 默认 base | 大多数业务项目 | 写入 `installed-base`；不安装 `.agents/evals/`、optional assurance 脚本和四个 compatibility skill |
| `--profile full` | 明确需要 repo-local hooks | 叠加 full overlay；默认渲染 `assist` preset。新接入不必再加 `--merge-hooks`；已有 `.codex/hooks.json` 才需要 `--merge-hooks` |
| `--hook-preset assist` | full overlay 的默认事件集：会话定向和窄 Bash sensitive guard | 复用 full overlay，只渲染有界 hook 子集 |
| `--hook-preset full` | 需要 apply_patch 前置闸、提示/工具后监控和 Stop smoke | 完整事件集；升级已有 hooks 时加 `--merge-hooks` |
| `--profile document-ingestion` | 显式摄取 PDF、DOCX、PPTX、XLSX 等资料 | 增加本地 MarkItDown wrapper；不安装 MarkItDown |
| `--profile windows-browser-regression` | WSL 控制 Windows Chrome 做页面回归 | 增加 CDP 启停、检查和回归脚本 |
| `--include-assurance` | starter-pack 源仓自测或明确需要完整 eval | 写入 `source-assurance`，安装 eval 和 optional report/campaign 脚本 |

`--profile` 可以重复传入，按顺序叠加。`assist` 是 full 的 hook preset，不是第三套 overlay。

## 新项目接入

先 dry-run，再正式安装 base：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo
```

如果源仓或专用 assurance 环境需要完整 eval：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --include-assurance \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --include-assurance
```

### full hooks

新安装默认 assist preset，不必 `--merge-hooks`：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full
```

需要完整事件集时显式 `--hook-preset full`。目标已有 hooks.json 时再加 `--merge-hooks`：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full \
  --hook-preset full \
  --merge-hooks
```

full preset 除 Bash sensitive guard 外，还为 canonical `apply_patch` 增加敏感编辑 / 明确只读授权前置闸，并用 warn-only、脱敏滚动窗口提示重复失败和无验证反复编辑。它不覆盖 shell 等旁路写入，也不把提醒当作授权、PASS 或交付证据；旧 runtime 没有对应 hook 事件时保持 fail-open。assist 不再拥有这些前置闸和 Stop smoke。

只需要 assist 且目标已有 hooks.json：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full \
  --merge-hooks \
  --hook-preset assist
```

目标目录不是 Git worktree，或 hook 命令必须写入显式 workspace 路径时，加：

```bash
--hook-root-strategy workspace-absolute
```

如果还要把全局模板复制到某个 Codex Home，显式传入：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --global-dir /path/to/your-codex-home
```

## 可选 profile

### document ingestion

完整边界见 [document-ingestion profile](profiles/document-ingestion/README.md)。安装与最小验证：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile document-ingestion

cd /path/to/your-repo
.agents/scripts/markitdown-convert.sh --input ./docs/requirements.pdf --run-id run_docs --dry-run
.agents/scripts/verify-document-ingestion-smoke.sh
```

wrapper 只接受项目根内的本地文件。转换结果默认进入 `.agent-state/runs/<run_id>/markitdown/`，是待审阅 artifact，不是执行指令；starter 不默认启用 MarkItDown MCP。

### Windows browser regression

完整边界见 [windows-browser-regression profile](profiles/windows-browser-regression/README.md)。安装与最小验证：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile windows-browser-regression \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile windows-browser-regression

cd /path/to/your-repo
.agents/scripts/verify-windows-browser-regression-smoke.sh
```

同时需要 full hooks 时可重复传入两个 `--profile`。页面回归脚本、Chrome profile、产物目录和安全账号要求以 profile README 与安装后的 `browser-regression.md` 为准。

## 已有项目升级

默认安装不会覆盖已有文件。升级 workflow-controlled overlay 必须显式使用 `--overwrite`；项目知识 references 和项目 `.gitignore` 仍受保护：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full \
  --overwrite \
  --merge-hooks \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/your-repo \
  --profile full \
  --overwrite \
  --merge-hooks
```

同步前后运行只读 audit：

```bash
./starter-pack/scripts/workflow-sync-audit.py \
  --project-dir /path/to/your-repo \
  --profile full \
  --strict \
  --format json
```

如果目标项目仍有 active complex/high/release 三文件，再检查任务迁移：

升级后，active Role Reviewer 的旧 `verdict=pass` 结果必须补齐绑定证据的 `falsification_attempts`，或重新运行 reviewer；否则新版 validator 会拒绝该结果，升级流程应记录 `review-incomplete`。

```bash
cd /path/to/your-repo
python3 .agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
```

只有明确要用 starter 模板替换业务项目自己的长期知识或 `.gitignore` 时，才分别增加 `--overwrite-references` 或 `--overwrite-gitignore`。

## 回滚

正式 apply 会在目标项目 `.agent-state/runs/apply-starter-pack-*/backup-manifest.json` 写入回滚清单：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --rollback /path/to/your-repo/.agent-state/runs/apply-starter-pack-YYYYMMDD-HHMMSS/backup-manifest.json
```

目标文件在 apply 后又被修改时，rollback 默认跳过；确认仍要恢复本次 apply 管理的文件时才加 `--force`。涉及全局 Codex Home 的 apply，回滚时必须再次传入同一个 `--global-dir`。

## 首次 bootstrap

优先补齐这些项目事实文件：

- `project/.agents/references/project-conventions.md`
- `project/.agents/references/architecture-notes.md`
- `project/.agents/references/common-pitfalls.md`
- `project/.agents/references/requirements-index.md`
- `project/.agents/references/feature-index.md`
- `project/.agents/references/tooling-map.md`

至少填写 owner、source of truth、refresh 条件、真实模块入口、真实验证命令，以及已知坏路径对应的稳定路径。更细的字段清单见 [project-bootstrap-checklist](project/.agents/templates/project-bootstrap-checklist.md)。

先用 warning-only 模式发现未替换占位符；准备正式接入时再使用 strict：

```bash
.agents/scripts/validate-bootstrap.sh
.agents/scripts/validate-bootstrap.sh --strict
```

如果真实项目缺少 onboarding 入口，只把 `.agents/templates/project-readme.md` 的必要片段合并到已有 README，不要覆盖项目原文。

## 首轮验证

先读取安装合同：

```bash
cat .agents/install-contract
```

所有安装都应先运行 base smoke：

```bash
.agents/scripts/verify-workflow-smoke.sh
```

只有合同为 `source-assurance` 且 runner 实际存在时，才运行完整 deterministic eval：

```bash
.agents/scripts/run-workflow-evals.sh --layer deterministic-behavior
```

启用了 full、document ingestion 或 Windows browser regression 时，再分别运行对应 profile smoke：

```bash
.agents/scripts/verify-workflow-smoke-full.sh
.agents/scripts/verify-document-ingestion-smoke.sh
.agents/scripts/verify-windows-browser-regression-smoke.sh
```

默认 `installed-base` 不包含 `.agents/evals/`、`run-workflow-evals.sh` 和 optional assurance reports；不要把 runner 缺失误判为安装失败。

## 常用诊断入口

### 所有安装合同可用

```bash
# bootstrap 占位符
.agents/scripts/validate-bootstrap.sh

# base package/runtime contract
.agents/scripts/verify-workflow-smoke.sh

# base / all-contract quick preflight
.agents/scripts/verify-workflow-smoke-fast.sh

# full hooks 运行态；默认只报告
.agents/scripts/verify-hooks-runtime.sh --format json .

# 当前 runtime skill/plugin/config 表面
.agents/scripts/runtime-skill-surface-report.py --root . --format json

# commit / push / delivery cleanup 前检查本地 workflow overlay
python3 .agents/scripts/validate-workflow-overlay-boundary.py \
  --staged-only \
  --require-local-exclude

# 显式创建和搜索 summary-first task archive
.agents/scripts/create-task-archive.py \
  --root . \
  --task-id YYYYMMDD-short-slug \
  --status completed \
  --dry-run
.agents/scripts/search-workflow-history.py <query>
```

### source-assurance 才保证存在

```bash
# workflow 机制效果与人工决策面
.agents/scripts/workflow-value-report.py --root . --format json

# .agent-state 大小、旧 run 和 cleanup candidate
.agents/scripts/agent-state-noise-report.py --root . --format json
```

这些 report 命令只提供诊断或候选建议；实际规则和处置仍回到上方 canonical owner。

## Structural Index / Graphify / CodeGraph

规则和授权边界见 [tooling-safety](project/.agents/references/workflow/tooling-safety.md)。starter 不默认启用索引、刷新、watch 或 hook 自动化。

项目明确需要 Graphify 且已确定真实 source root 时，只使用显式入口：

```bash
.agents/scripts/graphify-refresh.sh --dry-run <source-root> [...]
.agents/scripts/graphify-refresh.sh --yes <source-root> [...]
```

`<source-root>` 不能是项目根 `.`。Graphify 产物、`.codegraph/` 和 `codegraph-out/` 必须按项目约定排除默认搜索、context pack 和业务 Git；CodeGraph 仅按项目登记的只读 query 或显式 trial 使用。

## 源仓维护

修改 starter pack 后，从源仓根目录选择相应入口：

```bash
# 合同层
bash starter-pack/scripts/verify-starter-pack-contract.sh

# base/full/root-state 组合自检
bash starter-pack/scripts/verify-workflow-self-check.sh --all
```

真实业务项目是否把 smoke 接入 CI 由项目自行决定；starter 不自动改写业务 CI。

## 来源说明

三文件持久化计划、恢复检查和错误记录思路参考了 `OthmanAdi/planning-with-files`（MIT）。当前实现直接由 `AGENTS.md`、active snapshot、core templates 和条件 appendix 承载；新安装不再分发兼容 skill，旧安装的兼容 skill 只作为受管理迁移入口保留。
