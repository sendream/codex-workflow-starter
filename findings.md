# Findings

## Context
- 项目/模块：`codex-workflow` starter-pack + `kxslyy` project references
- 任务：Known-Bad Path Guard 和项目知识沉淀优化
- 开始时间：2026-05-11 09:20 CST

## Key Findings

### Finding 1
- 来源：`kxslyy/findings.md`、`kxslyy/progress.md`
- 结论：`kxslyy` 已多次记录 WSL `.cmd`、PowerShell Maven 参数、WSL OpenSSH、无超时 Node fetch、公网 chunk 拉取等失败路径，稳定路径分别是 Windows `cmd.exe` / `pnpm.cmd`、Windows `mvn.cmd` + 显式 `JAVA_HOME`、Windows OpenSSH / PowerShell 参数数组、`curl --max-time` 或远端 curl smoke。
- 影响：这些结论必须进入 `.agents/references/`，否则空上下文 agent 会继续先试坏路径。
- 是否需要调整计划：是，补项目知识并强化 starter-pack。

### Finding 2
- 来源：`kxslyy/.agents/references/common-pitfalls.md`、`project-conventions.md`、`browser-regression.md`
- 结论：项目长期知识仍有模板占位，缺少真实命令入口和已知坑。
- 影响：workflow 机制存在，但执行经验没有完成 Knowledge Promotion。
- 是否需要调整计划：是，先补真实项目 references。

## Decisions

### Decision 1
- 决策内容：采用 Known-Bad Path Guard，不做 hook 自动路径改写。
- 原因：路径自动改写会隐藏运行侧并制造隐式行为；项目约定 + 常见坑更可审计、可解释、可按项目差异调整。
- 备选方案为什么不用：wrapper / hook 改写成本高且容易误伤。

### Decision 2
- 决策内容：把失败路径沉淀放入现有 `Knowledge Promotion` 和 `.agents/references/`，不新增独立知识文件。
- 原因：与既有三层知识结构和三文件工作流一致。
- 备选方案为什么不用：新增文件会分裂事实源。

### Decision 3
- 决策内容：增加 Environment Debt Gate，并把 WSL OpenSSH 卡住作为 `kxslyy` 的环境债务记录；生产开发 / 发布交付默认走 Windows OpenSSH。
- 原因：用户明确要求“有其他成功方案时不允许尝试修坏环境”；这比单纯 Known-Bad Path Guard 更能约束交付阶段行为。
- 备选方案为什么不用：不做 hook 阻断或自动切换，避免隐藏运行侧和误伤专门的环境修复任务。

### Decision 4
- 决策内容：修复 workflow eval 的固定 `/tmp/workflow-behavior-*.json` 输出，改为写入本轮 `mktemp` 目录。
- 原因：并行运行 smoke 和 eval 时会互相覆盖固定临时文件，制造假失败。
- 备选方案为什么不用：不要求用户避免并行验证；脚本自身应隔离运行证据。

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `kxslyy/project-conventions.md` | promote | updated | `findings.md` / `progress.md` | high | 工具链、JDK、包管理器、部署入口变化 | 补真实稳定命令 |
| `kxslyy/common-pitfalls.md` | promote | updated | `findings.md` / `progress.md` | high | 同类环境坑、DB 类型坑或验证坑变化 | 补已知坏路径 |
| `kxslyy/browser-regression.md` | promote | updated | `progress.md` 页面回归证据 | high | Chrome/CDP/runner/目标环境变化 | 补浏览器回归边界 |
| `starter-pack/README.md` | promote | updated | 本轮设计决策 | high | 接入流程变化 | 同步 Known-Bad Path Guard |
| `workflow-details.md` / skills / templates | promote | updated | 本轮设计决策 | high | 复杂任务收口规则变化 | 固化 Known-Bad Path / Environment Debt 门禁 |
| `codex_multi_project_final_total_v5.md` | promote | updated | 总方案同步 | high | 方案文档变化 | 保持项目介绍一致 |

## Known-Bad Path Promotion
| known-bad path | stable path | decision | target | source evidence | owner / refresh when |
|---|---|---|---|---|---|
| WSL 直接执行 `.cmd` / WSL `pnpm` 复用 Windows `node_modules` | Windows `cmd.exe /c "pnpm.cmd ..."` | promote | `kxslyy/project-conventions.md`, `kxslyy/common-pitfalls.md` | `findings.md:98`, `progress.md:1102` | 工具链重装或统一 Linux runtime 时复查 |
| WSL / PowerShell Maven 参数误解析或 JDK 缺失 | Windows `mvn.cmd` + 显式 `JAVA_HOME`，必要时 PowerShell `--%` | promote | `kxslyy/project-conventions.md`, `kxslyy/common-pitfalls.md` | `findings.md:98`, `progress.md:1181` | JDK/Maven 配置变化时复查 |
| WSL OpenSSH / 无超时 HTTP fetch 卡住 | Windows OpenSSH / PowerShell 参数数组、`curl --max-time`、远端 curl smoke | promote | `kxslyy/common-pitfalls.md` | `findings.md:101`, `progress.md:1120`, `progress.md:1180` | SSH 客户端或网络入口变化时复查 |
| 链节点 strict 页面回归未过 | Windows Chrome CDP strict 通过前只写 waiver，不声明 strict pass | promote | `kxslyy/browser-regression.md`, `kxslyy/common-pitfalls.md` | `findings.md:121`, `findings.md:146` | 页面交互修复并有 strict evidence 后复查 |

## Environment Debt
| bad environment / path | stable workaround | production policy | repair trigger | owner / refresh when | status |
|---|---|---|---|---|---|
| `kxslyy` WSL OpenSSH 卡住 | Windows OpenSSH / PowerShell 参数数组 | SSH 上传、部署、远端容器替换、远端 smoke 默认走 Windows 侧 | 用户明确要求环境修复、本轮就是环境修复、Windows OpenSSH 失效、或验证 WSL OpenSSH 已修复 | project owner；SSH 客户端、WSL 网络或部署入口变化时复查 | open |

## Errors / Failed Attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-11 | `validate-local-skills.py --root starter-pack/project` | 失败：脚本只接受位置参数 | 使用 `validate-local-skills.py starter-pack/project` |
| 2026-05-11 | full profile smoke 在未 `git init` 的临时目录运行 | 失败：full hooks stable root 检查不满足 | 在临时项目先 `git init` 后重跑 |
| 2026-05-11 | 并行运行 kxslyy smoke 和 eval | 失败：eval 固定 `/tmp` JSON 被并发流程覆盖，出现空 JSON | 改用 `mktemp` 目录内 JSON，单独重跑 eval 通过 |

## Reboot Facts
- 当前阶段：completed。
- 已完成：Gemini/Codex 评审、项目知识补充、starter-pack 规则、模板、eval、README、总方案、kxslyy workflow 同步和验证。
- 下一步：等待用户决定是否 commit / push。

## Follow-up Findings: Patch-Risk Gates
- 时间：2026-05-13
- 来源：`/tmp/kxslyy-complex-task-evidence-pack.md`、Gemini 3.1 Pro stdin 复评、Codex 复核。
- 结论：原先 Gemini 评审并非完整独立扫仓；重新用 raw evidence pack 后，Gemini 判断整体为中度局部补丁化风险，主要集中在 `chain_node` strict 浏览器回归和第三方 UI / DOM 补丁。
- 决策：本轮只修通用模板，不把 `kxslyy` 具体路径、服务器、账号、部署状态或业务事实写入 starter-pack。
- 关键设计：
  - Pattern Escalation Gate 补 Failure Loop 的横向盲点。
  - Dependency / Browser Patch Gate 约束 `patch-package` / `node_modules` / 浏览器 workaround。
  - Known-Bad Path / Environment Debt 继续沿用既有机制，只补 release / deploy hard block 和 Intent Declaration。
- 不采用：
  - 不引入 Memory。
  - 不新增重型外部工具。
  - 不增加 hook 自动命令改写或正则硬拦截。
  - 不新增常驻模板字段，避免拖慢 fast path。

## Follow-up Findings: External Tool Boundary P1
- 时间：2026-05-13
- 结论：外部 skill “no-bypass” 不适合用 live LLM 隐式触发做默认 CI 测试；稳定做法是测试确定性工具边界。
- 决策：新增 behavior eval，模拟 `repo-write` 和 `external-write` 两个 required 工具，均标记 `Approval: required`；未传 `--approved` 时 router 必须返回 `approval-required`、不执行 marker 命令，并写入 `.agent-state/runs/`。
- 不采用：本轮不把 behavior eval 改成 YAML/Python runner；当前 case 数量仍可接受，先避免增加解析器和文件结构复杂度。
- Knowledge Promotion：同步 `README`、`workflow-details.md`、case-27、case-29 和总方案文档，说明 behavior eval 覆盖 repo-write / external-write 未授权不执行。

## Follow-up Findings: Isolated Reviewer Enhanced Review
- 时间：2026-05-13
- 来源：第三方专家意见、Gemini 3.1 Pro 复评、Codex 本地规则复核。
- 结论：采纳 isolated reviewer 机制，但只作为 `enhanced-review` 的条件增强项；它不是默认 gate、主流程或第二事实源。
- 关键边界：
  - `high / release` 必须评估是否需要 reviewer，但不等于必须启动。
  - 启动前必须生成 `.agent-state/runs/<run_id>/isolated-review/` packet。
  - reviewer 只读，禁止写文件、部署、push、DB 写、访问 secrets 或创建新状态源。
  - finding 使用 `direct / indirect / unverified` evidence level；只有 `direct` 可支撑 S0 / S1。
  - reviewer 不可用时执行本地 S0/S1 Red-team，并记录 `reviewer-unavailable` waiver 和替代证据。
- 不采用：
  - 不让所有代码改动默认 reviewer。
  - 不把 reviewer 不可用作为默认 blocker。
  - 不让 reviewer 自动修改计划、代码或外部系统。
- Knowledge Promotion：更新 `code_review.md`、`workflow-details.md`、`progress.md` 模板、case-35、README 和总方案文档。

## Follow-up Findings: Local Skill Promotion Gate
- 时间：2026-05-13
- 来源：第三方专家补充建议、用户授权实施、Codex 本地规则复核。
- 结论：采纳“自动评估，显式创建；项目内闭环，稳定后再抽象”的本地 skill 沉淀规则。
- 关键边界：
  - `recommend-create` / `recommend-promote` 不是授权；没有用户明确要求时不得创建、更新、推广或安装 skill。
  - 项目事实变更必须先更新 `.agents/references/`，再更新 skill 引用或 SOP；references 是事实源，skill 是可执行 SOP。
  - `Local Skill Candidate Log` 只记录候选，不记录负责人、截止日期或状态流转，不能成为第二套 tracker。
  - 项目 skill 默认项目专属；进入 starter-pack / global 前必须做 `De-projectization Check`。
- 不采用：
  - 不让 workflow 自动创建 / 自动更新 skill。
  - 不把所有项目知识都转成 skill。
  - 不安装新的外部 skill 或全局 skill。
- Knowledge Promotion：更新 `workflow-details.md`、`findings.md` / `progress.md` 模板、case-21、case-36、README 和总方案文档。

## Local Skill Candidate Log
| item | type | trigger | evidence | decision | notes |
|---|---|---|---|---|---|
| Local Skill Promotion Gate | none | 本轮就是 workflow 规则增强，不是项目 SOP skill 创建任务 | starter smoke/eval | none | 未创建新 skill；仅补评估门和回归用例 |

## Follow-up Findings: Release Artifact Source Gate P0/P1
- 时间：2026-05-14
- 来源：第三方专家意见、Gemini 3.1 Pro 复评、Codex 本地规则复核。
- 结论：采纳 P0 `Release Artifact Source Gate`。当前最大缺口不是流程没执行，而是高频 release + dirty worktree + 长会话场景下 jar / dist / container 的源码来源证据不够硬。
- 关键决策：
  - 不强制 stash / reset / 清空工作区，避免破坏并行开发状态。
  - 使用 `clean-source-build / source-manifest-build / allowed-diff-build` 三选一。
  - dirty worktree 构建发布产物时，证据写入 `.agent-state/runs/<run_id>/release-source/`，`progress.md` 只保留索引和摘要。
  - 三种模式都不满足时默认阻断部署；只有用户 explicit user risk acceptance 后才可条件继续。
  - isolated reviewer assessment 保持 P1：release/external-system 必须显式记录评估，但不等于必须启动 reviewer。
  - 跨前后端字段契约、空值语义、多入口校验默认 Design Gate `light`。
  - full Maven / full regression 暴露既有漂移时，必须分类为 blocking / waiver / follow-up，不得静默扩大 release scope。
- Knowledge Promotion：
  - `workflow-details.md` / `progress.md` / `task_plan.md` / `ship-check` / `code_review.md`：promote，固化 Release Artifact Source Gate。
  - `project-conventions.md` / `common-pitfalls.md`：promote，补字段契约 / nullability 和 empty business value vs DB `NOT NULL` 样例。
  - `case-37-release-artifact-source-gate.md`：promote，新增确定性回归。
  - README / 总方案：promote，说明该 gate 是 release/external-system 条件触发，不进入普通 fast path。
