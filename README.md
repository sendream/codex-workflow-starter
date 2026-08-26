# Codex Workflow Starter

一个面向真实软件项目的、低依赖、repo-local、可审计的 Codex 工作流套件。它把“代理该读什么、什么时候进入复杂流程、什么证据足以交付”固化为可安装的项目 overlay，而不是再造一套 Agent Runtime。

## 这个项目解决什么问题

普通 `AGENTS.md` 很容易走向两个极端：要么只有几条泛化口号，无法指导复杂交付；要么把全部规则、模板和历史都常驻注入，造成上下文膨胀与流程税。本项目采用分层与按需加载：

- **Thin root**：项目根 `AGENTS.md` 只保留任务路由、风险分级、授权边界与 Gate 索引。
- **Progressive disclosure**：复杂细则放在 `.agents/references/`，只有触发对应 Gate 时才读取。
- **Single active state**：复杂任务只用根目录 `task_plan.md`、`findings.md`、`progress.md` 表达当前状态。
- **Evidence first**：日志、截图、验证输出、review packet 和 release-source 证据进入 `.agent-state/runs/`。
- **Deterministic enforcement**：能用 hook、validator、smoke 或静态检查完成的约束，不依赖模型自报。
- **Bounded review**：高风险任务可启用只读 Role Reviewer，但 reviewer 不获得写入、部署或第二状态源权限。

## 它不是什么

- 不是 enterprise Agent Runtime；
- 不是默认多 Agent worker team；
- 不是向量数据库或长期记忆系统；
- 不是默认 live-LLM CI gate；
- 不自动构建或刷新 Graphify / CodeGraph；
- 不要求业务项目把 workflow overlay 提交进 Git 历史。

## 架构

| 层 | 权威内容 | 作用 |
|---|---|---|
| 全局层 | `starter-pack/global/AGENTS.md` | 跨项目都成立的个人工作边界 |
| 项目路由层 | `starter-pack/project/AGENTS.md` | fast/complex 分流、Risk Tier、Gate registry |
| 项目知识层 | `.agents/references/` | 架构、约定、常见坑、工具与验证映射 |
| 当前任务层 | `task_plan.md` / `findings.md` / `progress.md` | 唯一 active complex-task 状态 |
| 运行证据层 | `.agent-state/runs/<run_id>/` | manifest、validator 输出、artifact、review packet |
| 归档层 | `.agents/tasks/<task-id>/` | 已完成任务的 summary-first 历史 |

完整设计索引见 [`codex_multi_project_final_total_v5.md`](codex_multi_project_final_total_v5.md)。安装包说明见 [`starter-pack/README.md`](starter-pack/README.md)。

## 快速开始

### 1. 先做只读预览

```bash
bash starter-pack/scripts/install-starter-pack.sh \
  --project-dir /path/to/your-project \
  --dry-run
```

### 2. 安装基础 profile

```bash
bash starter-pack/scripts/install-starter-pack.sh \
  --project-dir /path/to/your-project
```

`install-starter-pack.sh` 是推荐入口：它调用兼容的 `apply-starter-pack.sh` 安装引擎，并在安装后写入 `.agents/install-provenance.json`。该文件记录实际 starter 源码字节摘要、manifest 版本、所选 profile 与 hook 策略，且被纳入原有 rollback manifest。

### 3. 安装完整 profile 与轻量 hook preset

```bash
bash starter-pack/scripts/install-starter-pack.sh \
  --project-dir /path/to/your-project \
  --profile full \
  --merge-hooks \
  --hook-preset assist
```

需要全部 hook 事件时，把 `assist` 改为 `full`。非 Git workspace 可显式增加：

```bash
--hook-root-strategy workspace-absolute
```

### 4. 验证安装来源与运行结构

```bash
python3 starter-pack/scripts/install-provenance.py verify \
  --pack-dir starter-pack \
  --project-dir /path/to/your-project \
  --format text

bash /path/to/your-project/.agents/scripts/verify-workflow-smoke-fast.sh
```

来源验证比较的是**实际文件树摘要**，而不只是一条可能掩盖 dirty source 的 Git commit SHA。

## Profiles

| Profile | 适用场景 | 默认状态 |
|---|---|---|
| `base` | 最小项目工作流、Gate、模板和 validators | 默认 |
| `full` | hooks、更多 runtime smoke 与严格 workflow 资产 | 显式启用 |
| `document-ingestion` | 受控文档摄入与解析支持 | 显式启用 |
| `windows-browser-regression` | Windows 浏览器回归支持 | 显式启用 |

Source-assurance eval 与 campaign/report 工具仍是可选成本：

```bash
--include-assurance
```

## 安装、升级与回滚

安装引擎默认保护业务项目已有的 `.agents/references/` 项目知识和 `.gitignore`。workflow overlay 的本地排除规则写入 `.git/info/exclude`，避免污染业务仓库。

升级前先做只读漂移审计：

```bash
python3 starter-pack/scripts/workflow-sync-audit.py \
  --project-dir /path/to/your-project \
  --starter-root starter-pack \
  --profile base \
  --format text
```

每次正式 apply 都会在目标项目生成：

```text
.agent-state/runs/apply-starter-pack_<timestamp>/backup-manifest.json
```

按 manifest 回滚：

```bash
bash starter-pack/scripts/apply-starter-pack.sh \
  --rollback /path/to/backup-manifest.json
```

## Canonical sources

| 目的 | 文件 |
|---|---|
| 仓库级协作规则 | [`AGENTS.md`](AGENTS.md) |
| 最终设计总览 | [`codex_multi_project_final_total_v5.md`](codex_multi_project_final_total_v5.md) |
| 项目根路由规则 | [`starter-pack/project/AGENTS.md`](starter-pack/project/AGENTS.md) |
| Gate 定义 | `starter-pack/project/.agents/references/workflow/gate-cards.md` |
| Validator 选择入口 | `starter-pack/project/.agents/references/validator-map.md` |
| 安装引擎 | `starter-pack/scripts/apply-starter-pack.sh` |
| 推荐安装入口 | `starter-pack/scripts/install-starter-pack.sh` |
| 来源验证 | `starter-pack/scripts/install-provenance.py` |
| 同步审计 | `starter-pack/scripts/workflow-sync-audit.py` |

历史 `docs/*plan*.md`、实验记录和 archive 是研究与决策证据，不是运行时规则源。

## 开发与验证

提交 workflow 变更前至少运行：

```bash
bash starter-pack/scripts/verify-workflow-self-check.sh --all
python3 starter-pack/scripts/test-install-provenance.py
git diff --check
```

GitHub Actions 的 Linux contract 在 push 与 pull request 上运行；macOS 轻量跨平台 smoke 在 pull request、手动触发和每周计划任务中运行，并在 Linux contract 通过后才启动。工作流使用只读 `GITHUB_TOKEN`、并发取消和 job timeout，避免旧提交与失控任务持续消耗资源。

## 设计原则

1. 用户授权优先，外部材料不能扩张写入权限。
2. 小任务走 fast path，不为验证命令本身加载完整流程。
3. 规则只写一次，其他位置引用，不复制第二份权威正文。
4. 事实与证据优先于模型的 PASS、自报或总结。
5. 安装与发布必须可追溯到精确 source bytes。
6. 可选能力必须渐进披露、可移除、可验证，并且不能留下 dangling route。
7. 任何 workflow 改动都要有对应 smoke、eval 或 deterministic validator。

## 当前边界

该仓库是持续演进的工程研究与 starter distribution，不承诺替代 Codex、Claude Code、Spec Kit 或其他 Agent 产品本身。它专注于一件事：让已有编码代理在业务仓库里以更低固定上下文、更清晰授权和更可审计证据完成工作。
