# Codex 多项目方案 V5（低流程税工具接入层）

## 一句话定稿

这版是在 V4 治理增强版基础上，补齐“长期项目质量工具如何接入但不抬高默认流程税”的版本：

1. **复杂任务定义只有一个权威来源**
2. **需求索引 / 功能索引强制带 owner 和更新时间**
3. **`requirements-to-plan` 与 `ship-check` 默认显式触发**
4. **Structural Index / Graphify / CodeGraph 只在试点项目启用，并补生命周期管理**
5. **每个项目只允许一个权威 hooks 集成策略**
6. **每个项目保留一组固定 smoke cases 验证流程没有变差**
7. **复杂任务按 Risk Tier 决定流程强度，不按步骤数量一刀切**
8. **外部确定性工具统一登记到 tooling-map，不默认运行所有工具**
9. **Verification Matrix 把改动类型映射到最小必要验证**
10. **Stop hook 默认 warning，strict mode 才 block**
11. **release 任务必须记录变更清单、artifact source、验证豁免和 UI / 浏览器证据**
12. **repo-local skill 新增和修改是评估门，不自动创建；授权后才按 `$skill-creator` 规范制作，并用本地 validator 验证**
13. **WSL / Windows 路径策略显式化，不使用 PreToolUse 自动路径改写**
14. **敏感操作 guard 默认 warning-first，strict mode 才 block**
15. **Red-team checklist 融入 Code Review Gate，push 前必须本地自检**
16. **Impact Scope 辅助 Risk Tier，不新增第二套风险分级**
17. **Execution Table 承载 Micro-Spec / slice，不强制全任务 SDD**
18. **新项目冷启动按项目层 / 技术层 / 资产层摄入长期知识，不引入 Memory**
19. **Release Artifact Source Gate 用三选一来源证据约束 dirty worktree 构建产物，不强制 stash**
20. **Behavior Scenarios / Example Table 补齐需求到证据之间的轻量行为契约，不默认 Cucumber / Spec Kit**
21. **Traceability / Role Review Packet / Knowledge Promotion validator 只做结构检查，不创建第二套状态源**

目标：
- 多项目可长期维护
- 规则不漂移
- skill 不乱触发
- skill 不自我膨胀
- 图谱不失控
- hooks 不互相覆盖
- 流程升级后能回归验证
- 长期项目能持续推进，不因工具和 hooks 变重而卡住
- WSL / Windows、敏感操作、push 前收口有明确边界
- 空项目和无上下文 agent 初始化时，知道需求、技术坑、模型 / 数据 / 证据应该沉淀到哪里

---

## 这版修掉的 17 个缺陷

### 1. 唯一真相来源不清
修正：
- **复杂任务定义和强路由只允许写在项目根 `AGENTS.md`**
- 其他 skill、模板、参考文件只能引用，不能重新定义

### 2. `requirements-index.md` / `feature-index.md` 易过期
修正：
- 两个文件强制带：
  - `Last updated`
  - `Owner`
  - `Source of truth`
  - `Refresh when`

### 3. `requirements-to-plan` / `ship-check` 触发边界不够硬
修正：
- 默认按**显式触发优先**
- 不依赖隐式命中来决定是否运行

### 4. Structural Index 缺少生命周期管理
修正：
- 只在试点项目启用
- 必须明确：
  - provider 是 `none / graphify / codegraph / both`
  - 是否提交 `graphify-out/` / `.codegraph/` / `codegraph-out/`
  - 谁负责更新
  - 何时刷新 Graphify 或重新索引 CodeGraph
  - `.graphifyignore` / CodeGraph ignore 维护原则

### 5. hooks 集成可能冲突
修正：
- 每个项目只允许一个权威 hooks 策略
- 新工具集成 hooks 时必须 merge，不允许覆盖

### 6. 缺少评估闭环
修正：
- 每个项目都保留固定 smoke cases
- 每次更新流程 / skill 后至少跑一轮检查

### 7. 长期项目工具接入容易失控
修正：
- 新增 `.agents/references/tooling-map.md`
- 工具只登记状态、触发条件、命令和阻断策略
- ast-grep、Gitleaks、Semgrep、CodeQL、OpenRewrite、Repomix 等只作为候选确定性工具，不进入默认主流程
- 只有项目 owner 标记为 `block` 的工具失败时才阻断交付

### 8. 验证强度依赖临场判断
修正：
- 复杂任务必须判断 `Risk Tier`：`low / standard / high / release`
- `task_plan.md` 增加 `Requirement Contract`
- `task_plan.md` 增加 `Verification Matrix`
- `ship-check` 和 `code_review.md` 按风险和 tooling map 收口，而不是默认全量工具扫描

### 9. Stop hook 阻断过重
修正：
- full profile 的 Stop hook 默认只返回 warning
- 只有 `.agent-state/flags/planning-strict-stop.enabled` 或 `CODEX_PLANNING_STRICT_STOP=1` 启用时才 block；旧 `.agents/state/planning-strict-stop.enabled` 只做兼容读取
- 目标是提醒长期推进，不把每轮开发退出都变成流程税

### 9.1 运行态写入污染控制
修正：
- 新写入的 hooks flags、locks、smoke markers、run evidence 和 active-task scratch state 统一进入 `.agent-state/`
- `.agents/state` 和 `.agents/runs` 只保留旧路径兼容读取
- `.agents/tasks` 只作为已完成任务 handoff 归档；运行中 active task 不依赖写入 `.agents/tasks`
- 如果 `.agents/tasks` 不可写，归档动作降级到 `.agent-state/tasks/archive-ready/` 或输出手工归档建议，不阻断已验证交付

### 10. 发布任务容易被长期 dirty worktree 污染
修正：
- `progress.md` 增加 `Changed Files Manifest`
- `progress.md` 增加 `Verification Waivers`
- `progress.md` 增加 `Browser / UI Evidence`
- `ship-check` 检查归档路径，避免沿用上一任务的 `.agents/tasks/...`
- 重复出现的 WSL / Windows / 浏览器 / 构建坑必须判断是否沉淀到 `.agents/references/`

### 11. 长期项目新会话和多人协作容易丢上下文或污染工作区
修正：
- 提供 `.agents/templates/project-readme.md` 作为可合并 onboarding 片段，不自动覆盖真实项目 README
- `project-context` 只在新会话、陌生项目、用户询问“怎么开始项目”或需要确认项目边界时读取 README
- `findings.md` 使用 `Knowledge Promotion` 表判断稳定结论是否提升到 README 或 `.agents/references/`
- 增加 Known-Bad Path Guard：构建、测试、部署、SSH、浏览器、跨 WSL / Windows 或外部命令任务先查 `project-conventions.md` 和 `common-pitfalls.md`，已记录坏路径不作为默认首选
- 增加 Environment Debt Gate：已知坏环境有稳定替代方案时，生产开发 / 发布交付走稳定路径并记录环境债务；没有稳定替代方案时升级为当前 blocker
- `progress.md` 的 `Changed Files Manifest` 扩展 `repo / branch / base` 和 `collaboration notes`
- `task_plan.md` 增加条件式 `Architecture Impact`，默认 `none`
- 不新增独立 SCM / Knowledge 文件，不把这些能力接入自动 hooks

### 12. WSL / Windows 路径语义断裂
修正：
- 全局和项目规则显式区分 WSL shell 路径与 Windows 程序路径
- 必须转换时显式使用 `wslpath`
- 不使用 PreToolUse 自动改写命令参数

### 13. 敏感操作缺少动作级提醒
修正：
- 新增 sensitive guard
- 默认 warning-first
- full profile 只挂窄 `PreToolUse Bash`，只检查 Bash 命令文本，不做路径改写或长上下文注入
- 只有 strict flag 或环境变量启用时才事前 block
- 该 guard 不替代测试、tooling-router、ship-check 或 code review

### 14. 影响面判断只靠 Risk Tier
修正：
- 增加 `Impact Scope`：`visible / file-linked / cross-package / external-system`
- 只作为 Risk Tier 辅助维度
- 不新增 Type1/Type2/Type3 第二套主分级

### 15. Push 前缺少稳定收口
修正：
- Codex 被要求 commit / push 时必须执行 Push Gate
- push 前检查验证结果、Red-team checklist、敏感操作、脏文件、生成物和未验证风险
- staged/tracked diff 中 `.env*`、runtime data、dump、HAR、trace 或运行时大文件默认 S0 blocker
- 不默认安装全局 pre-push hook

### 16. 复杂任务证据口径分散
修正：
- 增加 Final Evidence Ledger，把 Verification Matrix、补充脚本、人工 QA 和 waiver 合成唯一验收口径
- 临时验证脚本作为交付证据时，必须捕获到 `.agent-state/runs/<run_id>/scripts/` 并记录 sha256、command 和 output artifact
- `release / external-system` 必须执行本地 S0/S1 Release Red-team；外部模型 reviewer 不强制，内部 Codex 只读 reviewer 仍按 Policy-Auto assessment / preferred 规则处理
- `high / release` 必须评估是否需要 isolated reviewer；这是 `enhanced-review` 的条件增强项，不是默认 gate 或第二事实源
- Tooling Gap Debt 和 Progress Compaction 只做轻量治理，不阻断普通任务
- Legacy Runs Hygiene 只作为显式维护 lane，不默认执行、不自动删除 evidence

### 17. 空项目冷启动知识容易散落
修正：
- 接收长篇项目背景、需求文档或初始化资料时，触发 `Cold-start Knowledge Ingestion`
- 不把原文塞进 `task_plan.md`，只提炼稳定事实到长期知识
- 用项目层 / 技术层 / 资产层作为知识治理分类法：
  - 项目层：业务边界、架构、功能、验证和部署
  - 技术层：技术栈、工具链、环境、常见坑和验证工具
  - 资产层：模型、数据集、benchmark、部署包，以及日志 / trace 的长期索引或代表性证据索引
- 物理文件仍复用 `.agents/references/` 的具象命名，不改成三层目录
- 不引入 Codex Memory；项目事实必须写入 repo 内可审计文件
- starter 默认不创建 `assets.md`，重资产项目才按需新增 `.agents/references/assets.md`，且只放长期资产索引

---

## 最终分层

## 1. 全局层
负责所有项目都共用的东西：

- 全局 `AGENTS.md`
- `superpowers`
- Codex 配置、认证、缓存、日志、历史

### 全局层原则
- 只放跨项目都成立的规则
- 不放任何项目知识
- 不放任何项目状态文件

---

## 2. 项目层
每个项目仓库单独维护：

- 项目 `AGENTS.md`
- `.agents/references/`
- `.agents/skills/`
- `.agents/templates/`
- `code_review.md`
- `docs/adr/`

### 项目层原则
- 只放这个项目自己的规则和知识
- 不依赖全局记忆理解项目
- 不跨项目共享需求索引、功能索引、架构说明、坑点
- `.agents/skills/` 只放项目本地 workflow skill；新增或大改时优先使用 Codex 内置 `$skill-creator`，提交前运行 `.agents/scripts/validate-local-skills.py`
- 新项目冷启动时，先按项目层 / 技术层 / 资产层提炼长期知识，再写入现有 `.agents/references/` 文件；不要把长篇资料原文写进三文件
- Memory 不保存项目协作事实；项目入口、路径、验证命令、架构、模型 / 数据 / 证据索引必须落到 repo 文件。Memory 只允许保存非项目事实的个人偏好

---

## 3. 复杂任务层
复杂任务统一走：

- `planning-with-files`
- `task_plan.md`
- `findings.md`
- `progress.md`

### 原则
- 小任务不强行 project-manage
- 复杂任务必须显式状态化
- handoff 通过 `progress.md` 固定结构完成

---

## 4. 复杂项目理解层
只在复杂项目里按需启用：

- Structural Index provider：`graphify / codegraph / both / none`
- 显式 `Structural Index Decision=query-existing / refresh-dry-run / trial-index-codegraph / refresh-and-query` 后读取已有 Graphify `graphify-out/GRAPH_REPORT.md` 或只读 CodeGraph 查询摘要；CodeGraph 建索引 / watch 只能作为项目级显式试点

### 原则
- 不全局默认开启
- 不替代 planning / review / verification
- Graphify 适合可审计结构报告，CodeGraph 适合实时 caller / callee / impact 线索；二者都只做复杂项目理解加速器

---

## 5. 质量工具接入层
只负责把确定性工具纳入项目质量体系，不接管 Codex 主流程：

- `.agents/references/tooling-map.md`
- `.agents/scripts/tooling-router.py`
- `Risk Tier`
- `Requirement Contract`
- `Verification Matrix`

### 原则
- 不默认运行所有工具
- 不把工具命令写进全局规则
- 不把工具自动运行写入 hooks
- 自动按需启用统一通过 `tooling-router.py --mode plan/run/validate`
- 需要人工确认的工具通过 `Approval: required` 标记；未获确认时 router 只返回 `approval-required`
- `tooling-router.py --mode run` 默认把运行证据写入 `.agent-state/runs/<run_id>/`；旧 `.agents/runs/<run_id>/` 只做兼容读取
- MarkItDown 归入 `document-convert`，只通过可选 `document-ingestion` profile 显式触发，不默认启用 MCP 或 URL 输入
- 只有项目 owner 标记为 `block` 的工具失败才阻断交付
- 工具输出只作为事实证据，不替代 planning、review、ship-check

---

## 多项目最终目录

## 一、全局目录

```text
GLOBAL_CODEX_HOME/
├─ AGENTS.md
├─ config.toml
├─ auth.json
├─ superpowers/
├─ sessions/
├─ log/
├─ sqlite/
├─ cache/
├─ history.jsonl
└─ 其他 Codex 自身状态文件
```

---

## 二、单项目目录

```text
project-x/
├─ AGENTS.md
├─ code_review.md
├─ docs/
│  └─ adr/
│     └─ 0001-template.md
├─ frontend/
│  └─ AGENTS.md              # 可选
├─ backend/
│  └─ AGENTS.md              # 可选
├─ infra/
│  └─ AGENTS.md              # 可选
├─ .agents/
│  ├─ references/
│  │  ├─ project-conventions.md
│  │  ├─ architecture-notes.md
│  │  ├─ common-pitfalls.md
│  │  ├─ requirements-index.md
│  │  ├─ feature-index.md
│  │  ├─ tooling-map.md
│  │  └─ assets.md              # 可选：重资产项目的长期资产索引，starter 默认不创建
│  ├─ skills/
│  │  ├─ project-context/
│  │  │  └─ SKILL.md
│  │  ├─ requirements-to-plan/
│  │  │  └─ SKILL.md
│  │  └─ ship-check/
│  │     └─ SKILL.md
│  ├─ scripts/
│  │  └─ verify.sh
│  ├─ templates/
│  │  ├─ task_plan.md
│  │  ├─ findings.md
│  │  └─ progress.md
│  └─ evals/
│     ├─ case-01-requirements-to-plan.md
│     ├─ case-02-cross-module-bug.md
│     ├─ case-03-ship-check.md
│     ├─ case-04-unknown-module-read.md
│     ├─ case-05-handoff-continuation.md
│     ├─ case-15-risk-tier-and-verification-matrix.md
│     ├─ case-16-tooling-map.md
│     ├─ case-17-stop-hook-soft-gate.md
│     ├─ case-18-tooling-router.md
│     ├─ case-19-release-hygiene.md
│     ├─ case-37-release-artifact-source-gate.md
│     └─ case-33-cold-start-knowledge-ingestion.md
├─ graphify-out/             # 按需启用
├─ .graphifyignore           # 按需启用
└─ .codex/
   ├─ hooks.json
   └─ skills/
      └─ planning-with-files/
```

---

## 全局 `AGENTS.md`（只放跨项目铁律）

```md
# AGENTS.md

## Communication
- 默认使用简体中文。
- 结论先行，只保留最短必要解释。
- 不复读背景，不重复已经解决的问题。
- 代码、命令、日志、报错保持原文，必要时补一句中文说明。

## Core behavior
- 从真实需求出发，优先选择最直接、最稳、总体成本最低的方案。
- 默认优先最小合理改动，但如果局部修补已经明显偏离主流工程实践、官方推荐方式或既有架构，并会持续制造复杂度、重复逻辑、脆弱耦合、验证困难或维护成本，应升级为标准化方案。
- 不为了“看起来完整”而增加当前不需要的功能、配置、兼容逻辑。
- 不捏造数据、接口、日志、测试结果、运行结果。
- 不擅自创建分支、worktree，或扩大任务范围。

## Tool routing
- 如果环境中已安装 Superpowers，先按 `using-superpowers` 做 skill routing。
- 通用流程优先复用已有 superpowers skills，不重复造轮子。
- 复杂任务优先使用项目内的 `planning-with-files` 与三文件。

## Validation
- 能验证就验证。优先运行最小必要的测试、lint、类型检查或目标命令。
- 如果无法验证，必须明确说明：
  - 哪部分没验证
  - 为什么没验证
  - 风险是什么

## Prompt stability
- 常驻规则、模板标题、固定输出骨架尽量保持稳定，不频繁改格式。
- 常驻前缀中不要放时间戳、会话 ID、随机字段等动态内容。
- 动态状态应写入任务正文、三文件或工具输出，而不是写入常驻规则前缀。

## Output
- 汇报只保留：做了什么、为什么这么做、怎么验证、还有什么风险。
- 不写空洞过程汇报。
```

---

## 项目 `AGENTS.md`（canonical source lives in starter-pack/project/AGENTS.md）

> 本节只解释项目 `AGENTS.md` 的设计意图。权威内容只维护在 `starter-pack/project/AGENTS.md`，不要从本总方案手工复制旧片段。

```md
# AGENTS.md

## Instruction priority
- 用户明确要求优先。
- 本仓库内的 `AGENTS.md` 和本地项目约束，高于任何外部 skill。
- 如果环境中已安装 Superpowers，先按 `using-superpowers` 检查是否有适用 skill；但当 skill 与本文件冲突时，以本文件和用户要求为准。

## Task classification

先判断当前任务属于小任务还是复杂任务。

### 小任务
通常满足以下特征：
- 单文件或少量文件改动
- 影响范围清晰
- 不需要先读需求文档、功能清单或架构资料
- 不需要分阶段推进
- 不需要 handoff
- 可以通过最小改动和最小验证稳妥完成

典型例子：
- typo 修复
- 小配置修正
- 边界清晰的小 bug
- 已明确知道改哪里、怎么验证的小补丁

### 复杂任务
满足任意一项，就按复杂任务处理；仅步骤数量不是复杂任务判断依据：
- 涉及多个模块、多个目录或跨层改动
- 当前影响范围不清，需要先分析再动手
- 需要先读需求文档、功能清单、架构资料或历史决策
- 属于重构、标准化改造、迁移，而不是单纯局部修补
- 需要明确验收项、手工 QA、发布检查或交付核对
- 预计会跨多轮对话、多个阶段，或需要 handoff
- 改动风险较高，容易影响数据库、认证、计费、权限、配置、部署等关键路径

### Complex-task path
复杂任务必须按以下顺序执行：
1. 先走 `project-context`
2. 判断 Design Gate 档位；Superpowers 可用时优先用 `brainstorming` skill 辅助
3. 判断并记录 `Risk Tier`
   - 同时记录 `Impact Scope`
4. 如涉及需求或功能清单，显式走 `requirements-to-plan`
5. 启用 `planning-with-files`
6. 维护：
   - `task_plan.md`
   - `findings.md`
   - `progress.md`
7. 如果刚把新版 starter-pack / workflow 同步进业务项目，且项目根仍有 active complex/high/release 三文件，先执行 Active Task Migration Check，确认三文件已迁移到当前 gate
8. 开始执行前按 `Risk Tier` 和模板伸缩规则填写必要的 `Requirement Contract`、`Negative Constraints`、`Verification Matrix`、`Execution Table` 等字段
9. 如果任务从纯验证、部署确认或问题定位演变成修改代码、改变产品行为、改变数据流、生产修复或跨模块改动，触发 Phase Change Gate：写代码前重判 `brainstorming` Design Gate、`Risk Tier`、`Architecture Impact`、`Test Strategy` 和 `Verification Matrix`
   - 跨前后端字段契约、空值语义、导入导出或多入口校验默认 Design Gate `light`，记录字段契约、空值策略、影响入口、兼容性和验证证据。
10. 写代码或扩大范围前执行 Read-Before-Decide
11. 如需要外部工具，读取 `.agents/references/tooling-map.md`，只按当前风险选择必要工具
12. 如果 `Risk Tier` 是 `high` 或 `release`，至少运行 `tooling-router.py --mode plan` 并记录 plan/run/skip reason
13. 如果 `high` / `release` 且需求、领域词汇、历史决策、权限、数据流或架构边界不清，完成轻量 `Grill Check`
14. 如果 `high` / `release` 行为变化、bugfix、核心逻辑或跨层改动，完成 `Test Evidence Gate`
15. 阶段切换时写 `handoff`
16. 接近完成时显式走 `ship-check`
17. 最后按 `Code Review Gate` 做收口；如要 push，先执行 Push Gate

## Risk Tier
- `low`：最小验证，不强制完整三文件。
- `standard`：普通代码改动，focused 验证 + local checklist。
- `high`：跨模块、高风险或标准化改造，必须填写 `Requirement Contract` 和 `Verification Matrix`。
- `release`：发布、部署或关键交付收口，必须补发布前置项、回退点、人工 QA、release note、变更清单和 UI / 浏览器证据。

## Impact Scope
- `visible`：只影响文案、样式、展示或文档。
- `file-linked`：少量相关文件或同一模块联动。
- `cross-package`：跨包、跨模块、跨前后端或跨仓库。
- `external-system`：涉及数据库、认证、权限、部署、生产配置、第三方服务或外部状态。

`Impact Scope` 只辅助 `Risk Tier`，不替代风险分级。

## Tooling Integration Layer
- `.agents/references/tooling-map.md` 是外部工具唯一登记入口。
- `.agents/scripts/tooling-router.py` 是自动按需选择和运行工具的唯一入口。
- 外部 skill 仓库只作为 catalog / marketplace，不是默认依赖；不批量安装到 Codex Home 或 starter-pack。
- 外部 skill 接入前必须做 intake：重复、状态源、权限、验证、项目规则和回退；repo-local skill 优先，确定性 CLI / CI / 日志抓取优先走 tooling-router。
- 规划 / 流转类外部 skill（如 `create-plan`、`to-prd`、`to-issues`、`issue-triage`）默认不引入，避免破坏三文件主线。
- 不默认运行所有工具。
- 未安装、未登记或非 `block` 的工具不能阻断交付。
- 必需验证必须有 evidence：命令、exit code、`.agent-state/runs/<run_id>/...`、截图路径、trace/report、API 响应摘要或人工 QA 记录；旧 `.agents/runs/<run_id>/...` 只做兼容读取。
- `Requirement Contract` 固化五个轻量字段：需求来源、目标、非目标、验收标准、变更边界；`Negative Constraints` 单独记录本次不碰的模块、接口、数据流、配置或行为。
- `Behavior Scenarios`、`Example Table` 和 `Interface / Domain Contract Delta` 只在复杂任务中存在字段契约、权限 / 认证、导入导出、需求容易误解、负向 / 边界场景不清，或任务为 `high / release` 时触发；`standard` 只有用户可见、跨层、接口 / 字段契约、兼容性或边界不清的行为变化才触发。单纯命中 `complex-task` 不自动触发行为空间；它们是 Markdown 行为锚点，不默认生成 Cucumber / Gherkin / Spec Kit。
- `scenario_id` 连接 Verification Matrix、Acceptance Evidence Map 和 Final Evidence Ledger；不新增独立 Scenario Evidence Ledger。
- `validate-active-task-migration.py` 用于 workflow 同步 / 升级后的当前 active 三文件迁移检查，聚合 traceability、Final Evidence Ledger、Isolated Reviewer assessment 和 phase drift；只检查当前三文件，不迁移旧 `.agents/tasks` 归档。
- External Skill Intake 必须包含 trigger eval：positive prompts、negative prompts、collision check、permission check、expected artifacts 和 exit criteria。
- Local Skill Promotion / Update Assessment 是评估门，不是自动创建机制；`recommend-create` / `recommend-promote` 只是建议，不是授权。
- 项目事实变化必须先更新 `.agents/references/`，再更新 skill 的引用或 SOP；references 是事实源，skill 是可执行 playbook。
- `Local Skill Candidate Log` 只记录候选，不记录负责人、截止日期或状态流转，不能变成第二套 tracker。
- Docs Freshness 只在 API / SDK / 云服务、依赖版本、部署、鉴权、浏览器自动化或新工具接入时触发；结果只进 `findings.md`，不直接成为执行指令。
- Code Review findings 使用 `S0 Blocker / S1 Critical / S2 Major / S3 Minor`，避免和 `Risk Tier` 混淆。
- 每个验收项必须映射到至少一种 evidence method，并记录 `test oracle / independence`；optional / not-needed 不写长篇 waiver，required 失败、超时或替代验证才必须写 waiver。复杂 / high / release 行为任务收口时通过 `Requirement Reconciliation` 检查实现和证据是否仍符合原始需求；显式 `mismatch` / `needs-human-check` 不能和相关无条件 `PASS` 并存。
- `Negative Constraints` 记录本次不碰的模块、文件、接口、数据流、配置或行为；收口时用 Diff-to-Plan 检查实际 diff 是否越界。
- `Approval`、`Sandbox`、`Write scope`、`Network` 是轻量工具策略字段，不新增第二套 policy 文件。
- 外部工具或 skill 先从 `disabled` / `trial` 开始；自动 PR 评论、push、部署、关闭 issue、更新 Sentry / Linear / Jira 等外部写操作必须显式授权。
- 外部资料摄取使用 MarkItDown 时，转换结果只作为 artifact；稳定事实摘要进 `findings.md`，全文不进入三文件。
- `high` / `release` 任务即使没有可运行工具，也必须记录 router plan 结果或不可用原因。
- Graphify 和 Repomix 这类重上下文工具保持显式触发。

## Release Hygiene
- `Local Workflow Overlay Boundary` 把 `AGENTS.md`、`.agents/`、`.agent-state/`、三文件、`code_review.md` 和 ignore 文件定义为本地 agent overlay；业务交付清理只能取消跟踪 / 排除 staging / 排除 package，不得删除本地 overlay。
- `validate-workflow-overlay-boundary.py` 检查 workflow overlay 是否存在、是否被 staged、是否 staged deletion，以及本地 exclude 是否覆盖；失败时不得继续 commit / push / delivery cleanup。
- `Changed Files Manifest` 区分本任务改动、既有脏文件、生成物和部署包。
- `Dirty Worktree Summary` 通过 `.agents/scripts/classify-worktree-dirty.py --format json` 或等效方式区分 sensitive、generated、workflow-state、source-or-doc 和 large；commit / push 前优先补 `--staged-only` 视角。
- `Run Evidence` 记录关键工具运行、状态和 `.agent-state/runs/<run_id>/manifest.json` / artifact 路径，不把长日志写进 `progress.md`。
- `Large Output Policy` 要求长 stdout/stderr、JSON、trace、HAR、扫描报告和大日志默认 artifact 化；三文件只保留 summary / path / exit code / hash。
- `Execution Loop Health` 记录重复失败任务的 exit reason、failure signature、retry count、changed strategy 和 blocker；用 `validate-execution-loop-health.py` 做结构检查。
- `Verification Script Capture` 记录临时验证脚本的 captured path、sha256、command 和 output artifact。
- `Final Evidence Ledger` 统一每个验收项最终状态：`PASS / MANUAL / WAIVED / FAILED / BLOCKED / NOT_APPLICABLE`。
- `validate-traceability.py` 只检查 acceptance / scenario / evidence / waiver 链路，不判断业务语义；fast path 不被强制拖入行为契约。
- `validate-role-review-packet.py` 检查只读 review packet 的必需文件、finding evidence level 和脱敏边界。
- `validate-knowledge-promotion.py` 检查 promote / defer 是否有 source、trust level 和 refresh when，不判断知识是否值得沉淀。
- `skill-curator-report.py` 只输出 repo-local skill 使用和候选信号，不自动创建、更新或推广 skill。
- `search-workflow-history.py` 只读搜索 summary / manifest，不读取 raw logs 或大 artifacts。
- `Release S0/S1 Red-team` 覆盖权限认证、生产配置、数据回退、tracked `.env` / runtime data、Release Artifact Source Gate 和 rollback point。
- `Release Artifact Source Gate` 要求 `release / external-system` 构建产物记录来源模式、clean source evidence、`intended-source-files.json` per-file sha、带 `build_command / created_at / artifact_sha256 / changed_source_files` 的 source manifest、artifact sha256 和无关 dirty source 处理结论；`allowed_source_files` / allowed diff 只作为旧包兼容，不强制 `git stash` / `git reset`，`git worktree` 只作为可选强审计路径。
- `Tooling Gaps` 记录 `release` 任务中匹配的 `secret-scan`、`dependency-scan` 或 `block` 工具 disabled / missing / skipped 的原因、替代证据和 owner。
- `Tooling Gap Debt` 记录 high / release 或重复 waiver 的长期缺口，不阻断普通任务。
- `Verification Waivers` 记录必需验证失败、超时、不可运行或被替代验证覆盖的原因、替代证据和 owner。
- `Browser / UI Evidence` 记录 release 级 UI / 浏览器改动的截图、trace、report、CDP check 或跳过原因。
- Handoff 的归档路径必须对应当前任务，不能沿用上一任务。

## Lightweight Handoff / Collaboration
- `README.md` 只作为 onboarding 导航，不替代 `AGENTS.md` 或 `.agents/references/`。
- starter 只提供 `.agents/templates/project-readme.md`，真实项目按需合并，不自动覆盖。
- `Knowledge Promotion` 写在 `findings.md`，用于决定 README / references 是否需要更新。
- Known-Bad Path Guard 写在 `project-context`、`workflow-details` 和 `ship-check`：已验证失败路径必须从三文件提升到 `common-pitfalls.md` / `project-conventions.md`，或明确 defer owner。
- Environment Debt Gate 写在 `AGENTS.md`、`project-context`、`workflow-details` 和 `ship-check`：已知坏环境有稳定替代方案时不在交付中顺手修环境；记录 bad environment、stable workaround、production policy、repair trigger、owner / refresh when。
- 多人协作、多子仓库或已有脏文件时，`Changed Files Manifest` 必须记录 `repo / branch / base` 和 `collaboration notes`。
- `Architecture Impact` 写在 `task_plan.md`，只有接口、数据流、领域语义、模块边界、权限 / 认证 / 部署结构变化时才标记 `yes`。
- 这些能力是条件触发，不进入 fast path，不新增自动 hook。

### Fast path
如果不满足复杂任务条件，则走 fast path：
- 直接实施最小合理改动
- 做最小必要验证
- 简洁汇报改动、验证和剩余风险

## Single source of truth
- 复杂任务的定义以项目根目录 `AGENTS.md` 为唯一准则。
- 其他 skill、模板和参考文件不得重新定义，只能引用或补充执行细节。

## Project behavior
- 先判断当前任务适合最小修复还是标准化改造。
- 如果局部修补已经明显偏离本项目既有架构，并会持续制造复杂度、重复逻辑、脆弱耦合、验证困难或维护成本，应升级为标准化方案。
- 项目长期知识优先写入 `.agents/references/`，不要塞回本文件。
- `README.md` 只作为新会话 / 新人接手的导航入口，不作为项目规则权威来源。
- 只有接口、数据流、领域语义、模块边界、权限 / 认证 / 部署结构变化时，才在 `task_plan.md` 标记 `Architecture Impact: yes`。

## Minimal context set
- 复杂任务开始前，先确定当前阶段的最小相关文件集合。
- 当前阶段只读取与本阶段实施、验证、handoff 直接相关的文件。
- 无关文件、无关历史、无关日志不进入当前阶段上下文。
- 如果文件集合继续膨胀，先拆阶段，再继续执行。

## Log handling
- 超长日志、trace、编译输出先摘要，再进入上下文。
- 优先保留关键错误片段、异常类型、模块名、调用链顶部和复现命令。
- 不把与当前问题无关的整段日志直接塞进上下文。

## Handoff
- 一个线程只处理一个清晰阶段，不把整个项目塞进一个线程。
- 同一问题若被纠正 2 次仍未走对，优先开新线程。
- 阶段切换、上下文过脏、进入 review / verify 时，必须写 `handoff`。
- 切换复杂任务前，先归档当前三文件；如果上一任务已完成但未归档，先归档或明确继续沿用原因。

## Project knowledge
- 本项目长期知识统一放在：
  - `.agents/references/project-conventions.md`
  - `.agents/references/architecture-notes.md`
  - `.agents/references/common-pitfalls.md`
  - `.agents/references/requirements-index.md`
  - `.agents/references/feature-index.md`
  - `.agents/references/tooling-map.md`

## Review / validation
- 项目级 review 优先参考根目录 `code_review.md`。
- 行为变化、缺陷修复、关键实现替换后，优先补齐或更新最小必要测试。
- 复杂任务按 `Verification Matrix` 验证。
- `Verification Matrix` 先按 Test Strategy Ladder 选择最小充分验证层级，再落到具体命令、浏览器 / API / 数据证据和 waiver。
- `high` / `release` 且需求、领域词汇、历史决策、权限、数据流或架构边界不清时，必须做轻量 `Grill Check`：关键歧义、领域 / ADR 冲突、负向约束、推荐方案和用户确认状态；不强制完整外部 grill skill。
- `high` / `release` 行为变化、bugfix、核心逻辑或跨层改动必须做 `Test Evidence Gate`：优先修复前复现、行为 / 公共接口测试、API smoke、浏览器回归或人工 QA；项目无测试基础时写 waiver，不强行制造脆弱测试。
- bugfix、回归、测试失败、生产问题或用户可复现异常才启用轻量缺陷闭环：`findings.md` 记录 `Defect Records`，`task_plan.md` 记录 `Defect Closure Criteria`，`progress.md` 记录 `Defect Status`；非缺陷任务写 `not-needed`。缺陷关闭必须有修复前复现证据和修复后回归证据，无法复现时只能写 no-repro waiver。
- 同一错误连续失败 3 次必须停止盲目重试；第 2 次失败后的下一次尝试必须改变假设、命令、输入、路径或验证方式。涉及生产、数据库、权限、认证、部署或可能扩大损害的操作时，不等到第 3 次，先停下说明风险、当前证据和回退点。
- `local-checklist` 是混合审查：先确认机器验证，再做短语义审查；不能用 linter 替代需求、架构、数据和权限审查。
- 如需外部工具，按 `.agents/references/tooling-map.md` 的状态和阻断策略执行。
- `high` / `release` 任务通过 `Changed Files Manifest` 和 `Dirty Worktree Summary` 记录本任务改动、既有脏文件、敏感文件、生成物、大文件、部署包；多人协作场景补 `repo / branch / base` 和 `collaboration notes`。
- `release` / `external-system` 构建 jar / dist / container / 部署包时必须执行 Release Artifact Source Gate；dirty worktree 构建必须记录 `clean-source-build / source-manifest-build / allowed-diff-build` 之一和 `.agent-state/runs/<run_id>/release-source/`，否则默认阻断，除非用户显式接受风险。
- Red-team checklist 是 `Code Review Gate` 的子清单；普通任务 push 前轻量检查，`standard` 记录轻量结论，`high` / `release` 完整记录。
- Codex 被要求 push 前必须检查验证结果、敏感操作、脏文件、生成物和未验证风险。
- 长会话接近上下文上限、三文件明显膨胀或 remote compact 失败时，优先归档当前三文件并开启新会话；不要把旧长上下文当作唯一事实源。

## Environment / sensitive operation
- WSL shell 使用 `/mnt/<drive>/...` 或 Linux 路径。
- Windows 程序参数才使用 Windows 路径。
- 必须转换时显式使用 `wslpath`。
- 不使用 PreToolUse 自动路径改写。
- sensitive guard 只挂窄 `PreToolUse Bash`，默认 warning；strict flag 或环境变量启用时才事前 block。

## Structural Index governance
- Structural Index provider 只在试点项目按需启用，不全局默认开启。
- Provider 可为 `none / graphify / codegraph / both`；Graphify 产物、CodeGraph 本地索引或 MCP 入口、何时刷新 / 索引、谁负责维护，以 `project-conventions.md` 为准。
- Structural Index 只做复杂项目理解加速层，不替代 planning、review、verification、ship-check。

## Structural Index priority
- 如果项目启用了 provider，结构理解、依赖关系分析、影响范围判断可以在显式 `Structural Index Decision=query-existing` 后读取已有 Graphify `graphify-out/GRAPH_REPORT.md` 或只读 CodeGraph caller / callee / impact 查询摘要；不要默认读取。
- 优先读取已有摘要和架构笔记；只有 Structural Index 决策触发时再看结构报告 / 查询结果，然后再扩大源码扫描范围。
- 不直接把完整 `graph.json`、完整 `.codegraph` 数据库或长索引报告放进上下文。

## Hooks integration policy
- 每个项目只允许一个权威 `hooks.json` 入口。
- 新增工具时必须 merge，不允许覆盖已有 hooks。
- `planning-with-files` 的 hooks 优先保留。
- Structural Index 保持显式触发；tooling-router 和 hooks 不自动 refresh、rebuild、watch 或 index。
- `verify-hooks-runtime.sh` 默认只诊断；需要门禁时显式使用 `--fail-on-broken`、`--fail-on-degraded` 或 `--fail-on-duplicate-command-event`。

## Evaluation requirement
- 每次修改 `project-context`、`requirements-to-plan`、`ship-check`、模板或 Structural Index / Graphify / CodeGraph 使用规则后，必须至少跑一轮固定 smoke cases。
- workflow eval 必须包含低成本 deterministic behavior eval，覆盖 tooling-router evidence、approval-required、repo-write / external-write 未授权不执行、Graphify no-auto-refresh、CodeGraph no-auto-index / no-watch、staged sensitive/runtime blocker 和 hooks duplicate strict mode。
- 不靠主观感觉判断“这个流程更好了”。
- 如果 smoke cases 表现变差，先回退或修正，再继续推广。

## Done means
- 改动和需求对齐。
- 相关代码已更新到一致状态，没有半改半留。
- 对复杂任务：`task_plan.md`、`findings.md`、`progress.md` 已同步更新。
- 已完成最小必要验证，或已明确说明未验证部分。
```

---

## 项目知识层（强制治理字段版）

## `project-conventions.md`

```md
# Project Conventions

Last updated:
Owner:
Source of truth:
Refresh when:

> 只写稳定、长期有效、团队认可的项目约定。

## Package manager
- Preferred:
- Do not use:

## Build
- Main build command:
- Service-specific build commands:

## Test
- Main test command:
- Focused test command:
- E2E command:

## Quality gates
- Lint:
- Typecheck:
- Format:

## Architecture conventions
- Layering:
- Dependency direction:
- Error handling style:
- State management style:
- API client pattern:
- Data access pattern:

## Change rules
- When behavior changes:
- When API changes:
- When schema changes:
- When config changes:

## Delivery rules
- 是否允许直接改主分支：
- 是否允许创建 worktree：
- 是否需要用户确认后再做的大动作：

## Structural Index policy
- Provider：none / graphify / codegraph / both
- 是否提交 `graphify-out/` / `.codegraph/` / `codegraph-out/`：默认否
- Provider owner：
- 何时必须刷新 Graphify 或重新索引 CodeGraph：
- `.graphifyignore` / CodeGraph ignore 维护原则：

## Review expectations
- Minimum verification:
- Required docs updates:
- Required tests updates:

## Forbidden shortcuts
- Shortcut 1:
- Shortcut 2:
- Shortcut 3:
```

## `architecture-notes.md`

```md
# Architecture Notes

Last updated:
Owner:
Source of truth:
Refresh when:

## Purpose
记录这个项目的长期架构知识，帮助后续任务更快进入正确上下文。

## Entrypoints
- App entry:
- CLI entry:
- Worker entry:
- Test entry:

## Core modules
### `path/to/module-a`
- responsibility:
- key dependencies:
- common change risks:

### `path/to/module-b`
- responsibility:
- key dependencies:
- common change risks:

## Shared patterns
### Pattern 1
- what:
- where used:
- when to reuse:
- when not to reuse:

### Pattern 2
- what:
- where used:
- when to reuse:
- when not to reuse:

## Risk hotspots
### Hotspot 1
- area:
- why risky:
- how to verify safely:
```

## `common-pitfalls.md`

```md
# Common Pitfalls

Last updated:
Owner:
Source of truth:
Refresh when:

## Purpose
记录这个项目中反复出现的误判、假象、根因和正确检查方式。

## Pitfall 1
- Symptom:
- Real cause:
- Wrong shortcut to avoid:
- Correct check:
- Related files/modules:

## Pitfall: Known-Bad Environment Repair During Delivery
- Symptom: 已知坏环境已有稳定替代方案，但交付任务仍先尝试修环境
- Real cause: 环境债务和当前交付路径混在一起
- Wrong shortcut to avoid: 在稳定替代方案可用时默认重试或修复坏环境
- Correct check: 走稳定替代方案；把坏环境写入 Environment Debt；只有用户授权、环境修复任务、替代方案失效或验证坏路径已修复时才重试
- Related files/modules: `project-conventions.md`, `common-pitfalls.md`, `findings.md`, `progress.md`
```

## `requirements-index.md`

```md
# Requirements Index

Last updated:
Owner:
Source of truth:
Refresh when:

## Purpose
记录需求文档入口、文档优先级、需求与模块映射，供 requirements-to-plan 使用。

## Document priority
1. PRD:
2. 功能说明:
3. 历史变更说明:
4. 补充讨论记录:

## Requirement map
| Requirement ID | Title | Main docs | Related modules | Notes |
|---|---|---|---|---|
| R-001 |  |  |  |  |

## Notes
- 哪些文档是过时的：
- 哪些文档冲突时以谁为准：
```

## `feature-index.md`

```md
# Feature Index

Last updated:
Owner:
Source of truth:
Refresh when:

## Purpose
记录功能清单、状态、模块映射和验收入口，供 ship-check 使用。

| Feature ID | Feature | Status | Modules | Tests | Manual QA | Notes |
|---|---|---|---|---|---|---|
| F-001 |  | todo / partial / done |  |  |  |  |

## Release notes
- 当前版本重点功能：
- 未交付项：
- 风险项：
```

---

## repo-local skills（治理增强版）

`.agents/skills/` 中的 workflow skill 默认是项目专属资产，不是 Codex Home 全局 skill，也不是 starter-pack 自动成长出来的全局能力。

本地 skill 沉淀规则：
- 执行中发现重复 SOP / 重复坑，只能先记录到 `findings.md` 的 `Local Skill Candidate Log` 和 `progress.md` 的收口评估。
- 决策值只允许 `none / candidate / update-needed / recommend-create / recommend-promote / defer`。
- `recommend-create` / `recommend-promote` 不是授权；只有用户明确要求创建、更新或推广 skill 时才动手。
- skill 不得自动修改自己，不得自动安装到全局，不得创建第二套 plan / progress / handoff。
- 项目事实先进入 `.agents/references/`，skill 只引用事实源并描述可执行 SOP。
- 项目 skill 稳定使用 3-5 次，且覆盖不同场景、失败恢复、验证证据和负向触发后，才进入 starter-pack 抽象评估；含项目路径、主机、部署事实的 skill 必须先做 `De-projectization Check`。

## 1. `project-context/SKILL.md`

```md
---
name: project-context
description: Use when working in this repository and you need project-specific context, local conventions, architecture notes, graph report, common pitfalls, validation entrypoints, or handoff rules.
---

# Project Context Skill

## Purpose
This skill does not replace superpowers skills.
It only provides repository-specific context that generic skills do not know.

## When to use
Use this skill when:
- starting work in this repository
- entering an unfamiliar module
- checking project-specific validation commands
- deciding where repo conventions live
- preparing or consuming a handoff
- deciding whether a repeated friction should become a repo rule

## Task classification
Before acting, determine whether the task is a fast-path task or a complex task according to the repository `AGENTS.md`.
If it is a complex task, follow the complex-task path defined there.

## First reads
When entering a task, follow nearest applicable `AGENTS.md` routing first. Do not read Structural Index output, cold archives, or full references by default. Read only the context selected by risk tier and strong routing:
1. nearest applicable `AGENTS.md`
2. current task summary / three files only when the task is complex or already active
3. specific `.agents/references/*` files only when the routing table triggers them
4. Structural Index only through an explicit `Structural Index Decision`; never default-read `graphify-out/`, `.codegraph/`, or `codegraph-out/`
5. `code_review.md` only when entering review or near completion

## Large logs
When logs or traces are long:
- summarize first
- keep only the most relevant error lines
- preserve command, exception type, module/file name, and top stack frames
- only bring raw full logs in if the summary is insufficient
```

---

## 2. `requirements-to-plan/SKILL.md`

权威内容只维护在 `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`。

该 skill 的职责是把需求、PRD、功能清单或产品变更转换为 `task_plan.md` 中的 Requirement Contract、Negative Constraints、Behavior Scenarios / Example Table、Interface / Domain Contract Delta、Verification Matrix 和 Execution Table。

本总方案不再内嵌完整 skill 正文；如未来需要离线 appendix，只能从 canonical skill 文件生成，并标注 source、commit 和 generated time。

## 3. `ship-check/SKILL.md`

权威内容只维护在 `starter-pack/project/.agents/skills/ship-check/SKILL.md`。

该 skill 的职责是按风险分级检查交付状态，包括 acceptance / scenario / evidence 链路、Final Evidence Ledger、Verification Waivers、Dirty Worktree Summary、Release Artifact Source Gate、Role Review disposition 和 Push Gate 风险。

本总方案不再内嵌完整 skill 正文；如未来需要离线 appendix，只能从 canonical skill 文件生成，并标注 source、commit 和 generated time。

---

## 模板层（唯一 handoff 结构）

完整权威模板只维护在 `starter-pack/project/.agents/templates/` 下；本总方案只解释结构和设计意图，不再内嵌整份模板，避免和 starter-pack 漂移。

当前 canonical templates：
- `task_plan.md`：复杂任务的唯一计划、行为契约和验证矩阵入口。
- `findings.md`：事实、错误、决策、Knowledge Promotion、Real Task Feedback Loop 和 Local Skill Candidate Log。
- `progress.md`：当前状态、证据、waiver、release source、review disposition、Trace-to-Eval Intake 和 handoff。
- `role-review-packet.md`：isolated / role reviewer 的只读审查包骨架。
- `role-review-scenario-packet.md`：从 `task_plan.md` 派生的只读 scenario snapshot；不是项目状态源。

规则：
- 不在总方案手工复制 `task_plan.md / findings.md / progress.md` 长模板。
- 行为契约的唯一可维护源是 `task_plan.md` 的 `Behavior Scenarios`、`Example Table` 和 `Interface / Domain Contract Delta`。
- `Real Task Feedback Loop` 和 `Trace-to-Eval Intake` 只记录候选反馈，不自动创建 eval、skill、reference 或第二状态源；用于评价 workflow 机制收益 / 负收益的候选必须先做 epoch preflight，并带 `task_epoch / mechanism_id / introduced_at / applies_from / source_baseline`，避免把 legacy / migration 样本误判为 current 机制证据。
- 审查 / 评估 / 核查 / 复盘类任务的写入授权唯一记录在 `progress.md` 的 `Review / Audit Boundary`；接受 finding 不等于授权实现。
- reviewer packet 只能是 `.agent-state/runs/<run_id>/role-review/<role>/` 下的只读快照，不能成为第二套 plan / progress / spec。
- 如未来确实需要离线 appendix，只能从 canonical templates 生成，并标注 source 和 generated time。

---

## `code_review.md`（边界切清版）

```md
# Code Review Guide

## Role boundary
- `ship-check` 只回答：能不能交付
- `code_review` 只回答：代码质量和变更风险是否达标
- Review finding is not implementation authorization：Gemini、子 agent、第三方专家或本地 reviewer 的 finding 只先进入裁决；没有用户明确授权目标和写入范围，不得从审查直接改业务代码

## Review tiers
- `not-needed`：无行为变化。
- `micro-local-check`：fast path / low 小型行为变化，只看需求对齐、范围、最小验证和污染风险。
- `local-checklist`：standard 默认档位。
- `enhanced-review`：high / release 或明确高风险场景。

## Isolated Reviewer
- `high / release / external-system` 必须评估是否需要 isolated reviewer；必须评估不等于必须启动
- `Multi-Agent Role Assessment` 是 isolated reviewer 的角色化评估口径，不是默认多 agent 编队或 implementation worker 授权
- reviewer 可按 `requirements / plan-consistency / architecture / qa / security / release / knowledge / docs-api / mixed` 聚焦；角色只决定审查问题，不创建第二套状态源
- 默认最多 1 个 reviewer；只有 `release + external-system` 且风险面不同才允许 2 个；超过 2 个必须用户明确点名并给出范围 / 时间 / token 预算
- `release + external-system` 且涉及 auth / permission / DB / deploy / rollback / waiver / tooling gap 时，优先只读 reviewer
- 内部只读 reviewer 可用 `policy-auto` start authority；外部模型 reviewer 必须有 `external-standing-opt-in`、任务授权或会话授权
- `preferred` reviewer 具备 start authority 且工具政策允许时必须启动；未启动只能记录 `tool-unavailable / runtime-policy-blocked / explicit-delegation-required / packet-invalid / brief-invalid / review-incomplete / reviewer-timeout` 和 fallback，不能用“未授权”作为 policy-auto 跳过理由
- start authority 必须绑定当前 active task / run_id / repo path；任务切换、目标路径变化、权限扩大、跨会话恢复或 external-write 时自动失效
- 启动前准备 `.agent-state/runs/<run_id>/role-review/<role>/` review packet；旧 `isolated-review/` 只兼容读取
- packet 必须声明 `Agent Brief` 和 `Reviewer Policy`：Agent Brief 定义问题、task class、ownership 和 stop condition；Reviewer Policy 定义 `repo_write_scope=none`、packet-scoped result artifact、只读动作、禁止写 / deploy / push / secrets / second state source
- packet 不得包含 `.env`、私钥、token、生产凭据、未脱敏 HAR / trace 或数据库 dump
- finding 标注 `direct / indirect / unverified`；只有 `direct` 支持 S0 / S1
- reviewer 不可用、运行时政策阻断或显式委派缺失时执行本地 S0/S1 Red-team，并记录 typed fallback
- 主 Codex 逐条裁决：`accepted / rejected / needs-more-evidence / deferred`
- release / external-system 即使不启动 reviewer，也必须记录 assessment；dirty-worktree / deploy / rollback 是 preferred reviewer 的强信号

## Review checklist

### 1. Requirement alignment
- 这次改动是否真的解决了任务目标？
- 是否顺手扩大了任务范围？

### 2. Architecture / consistency
- 是否符合仓库既有分层和依赖方向？
- 是否复用了仓库里已有的成熟模式？
- 是否引入了新的不一致实现？

### 3. Simplicity
- 是否有更简单的实现？
- 是否引入了不必要抽象、配置、兼容逻辑？
- 是否增加了重复代码？

### 4. Risk / safety
- 是否碰到了数据库、认证、密钥、计费、删除、生产配置？
- 是否有回退点？

### 5. Validation
- 是否跑了最小必要验证？
- 未验证部分是否说清楚？

### 6. Handoff quality
- 三文件是否同步更新？
- 下一阶段起点和最大风险是否写清楚？
```

---

## Structural Index / Graphify / CodeGraph 治理规则

## 只在试点项目启用
Structural Index provider 只在满足以下条件的项目试点：
- 仓库较大
- 模块关系复杂
- 文档多且分散
- 你需要频繁回答架构 / 依赖 / 影响范围问题

## Structural Index 生命周期必须明确
每个启用 Structural Index provider 的项目，在 `project-conventions.md` 里写清：
- provider：none / graphify / codegraph / both
- 是否提交 `graphify-out/`、`.codegraph/` 或 `codegraph-out/`，默认否
- provider owner
- 何时必须刷新 Graphify 或重新索引 CodeGraph
- `.graphifyignore` / CodeGraph ignore 维护原则

## Structural Index 触发规则
- 小任务 / low：默认 `none`
- standard：默认 `none`；跨模块、陌生模块、影响范围不清、调用链复杂或重复定位失败时记录 Structural Index Decision
- high：架构影响、权限 / 认证、数据流、跨前后端或跨包影响时必须记录 Structural Index Decision，优先 `query-existing`
- release：external-system、生产部署、权限认证或数据链路任务至少检查已有 metadata freshness
- Decision modes：`none / query-existing / refresh-dry-run / trial-index-codegraph / refresh-and-query`
- 不允许所有项目默认 always-on
- 不允许每个任务都重建图谱、刷新索引或启动 CodeGraph watch
- tooling-router 可按项目配置运行只读 `graph-code-query`；`graph-code-index` / Graphify refresh 不得由 run 自动 refresh / index / watch
- Structural Index 输出是派生证据，只摘要稳定发现到 `findings.md`，不替代源码、测试、Requirement Contract 或用户指令

---

## 评估闭环

每个项目都保留固定 smoke cases：

- `case-01-requirements-to-plan.md`
- `case-02-cross-module-bug.md`
- `case-03-ship-check.md`
- `case-04-unknown-module-read.md`
- `case-05-handoff-continuation.md`
- `case-15-risk-tier-and-verification-matrix.md`
- `case-16-tooling-map.md`
- `case-17-stop-hook-soft-gate.md`
- `case-18-tooling-router.md`
- `case-19-release-hygiene.md`
- `case-20-lightweight-handoff-collaboration.md`
- `case-34-known-bad-path-knowledge.md`
- `case-37-release-artifact-source-gate.md`
- `case-44-execution-loop-health.md`
- `case-45-hermes-inspired-hardening.md`
- `case-56-requirement-reconciliation.md`

## 规则
- 每次修改 `project-context` / `requirements-to-plan` / `ship-check` / 模板后
- 至少跑一轮 smoke cases
- 如果行为变差，回退或继续修正
- 不靠主观感觉判断“这个流程更好了”

---

## 多项目运行规则

## 全局共享
所有项目共享：
- 全局 `AGENTS.md`
- `superpowers`
- Codex 配置、认证、缓存、日志、历史

## 项目隔离
每个项目独立维护：
- 项目 `AGENTS.md`
- `references`
- repo-local skills
- `templates`
- `code_review.md`
- `docs/adr/`
- `graphify-out/`（如启用）
- 三文件状态

## 切换项目
切换到新项目时：
1. 不带旧项目的 `task_plan / findings / progress`
2. 重新读取新项目的：
   - `AGENTS.md` 使用 thin-root：只保留任务分流、Risk Tier、强路由、否决规则和 Push Gate；细节迁到 `.agents/references/workflow-details.md`、skills、templates、`code_review.md` 和 `ship-check`。
   - `.agents/references/`
   - repo-local skills
3. 只保留全局通用习惯和 superpowers

---

## 最终落地顺序

### 第一步
确定全局层：
- 全局 `AGENTS.md`
- `superpowers`

### 第二步
给每个项目建最小骨架：
- 项目 `AGENTS.md`
- `code_review.md`
- `.agents/references/`
- `.agents/skills/project-context`

### 第三步
补桥接层：
- `requirements-to-plan`
- `ship-check`

### 第四步
复杂任务时启用：
- `planning-with-files`
- 三文件

### 第五步
只在试点复杂项目接入：
- `graphify`

### 第六步
补治理层：
- hooks policy
- graphify lifecycle
- smoke cases

---

## 最终一句话

V4 的核心不是“再加流程”，而是：

- **定义只写一次**
- **索引强制带 owner 和更新时间**
- **阶段性 skills 默认显式触发**
- **Structural Index / Graphify / CodeGraph 受治理，不乱扩**
- **hooks 只有一个权威策略**
- **工具接入只走 tooling-map，不默认全量运行**
- **复杂任务按 Risk Tier 和 Verification Matrix 控制验证强度**
- **Stop hook 默认提醒，strict 才阻断**
- **流程改完必须有回归检查**


---

## 固定 smoke cases（正式要求）

每个项目都保留固定 smoke cases：

- `case-01-requirements-to-plan.md`
- `case-02-cross-module-bug.md`
- `case-03-ship-check.md`
- `case-04-unknown-module-read.md`
- `case-05-handoff-continuation.md`
- `case-15-risk-tier-and-verification-matrix.md`
- `case-16-tooling-map.md`
- `case-17-stop-hook-soft-gate.md`
- `case-18-tooling-router.md`
- `case-19-release-hygiene.md`
- `case-56-requirement-reconciliation.md`

### 规则
- 每次修改 `project-context`、`requirements-to-plan`、`ship-check`、模板或 Structural Index / Graphify / CodeGraph 使用规则后
- 必须至少跑一轮固定 smoke cases
- 如果行为变差，先回退或继续修正
- 不靠主观感觉判断“这个流程更好了”

---

## 最终一句话

这份最终总版的核心是：

- **复杂任务定义只写一次**
- **索引文件强制带 owner、更新时间、来源和刷新条件**
- **阶段性 skills 默认显式触发**
- **Structural Index / Graphify / CodeGraph 只作为复杂项目的结构理解加速层**
- **外部确定性工具只通过 tooling-map 接入**
- **Risk Tier 和 Verification Matrix 保证低流程税与高质量之间可调节**
- **Stop hook 默认 soft gate，必要时 strict**
- **规则尽量缓存友好**
- **复杂任务只吃最小必要上下文**
- **长日志先净化再进入上下文**
- **流程更新必须经过固定 smoke cases 验证**
