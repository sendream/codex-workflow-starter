# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow`
- 任务：新增可选 `windows-browser-regression` profile
- 开始时间：2026-04-22

## Key Findings

### Finding 0
- 时间：2026-04-22
- 来源：流程减重评估
- 位置：`starter-pack/project/AGENTS.md`
- 结论：复杂任务触发条件中“需要 3 步及以上才能完成”偏宽。
- 影响：中等小改动容易误入三文件流程，增加日常开发认知负担。
- 处理：改成“3 个以上阶段，且存在跨模块、需求不清、风险较高或需要 handoff”等复合条件。

### Finding 1
- 时间：2026-04-22
- 来源：`diff` 复核
- 位置：`starter-pack/global/AGENTS.md` 与 `/mnt/d/WSL/codex-home/AGENTS.md`
- 结论：starter 全局模板弱于当前实际全局规则。
- 影响：新项目按 starter 接入时会缺失工程标准、Superpowers plugin 权威来源、Done means 等跨项目铁律。
- 处理：同步 starter 全局模板到当前稳定全局铁律，不引入项目知识。

### Finding 2
- 时间：2026-04-22
- 来源：根目录清单
- 位置：`/home/lsy/code/codex-workflow`
- 结论：方案仓库本身缺少根级 `AGENTS.md`。
- 影响：新会话容易只继承全局规则，误把这里当业务仓库扫描或修改不该动的路径。
- 处理：新增根级 `AGENTS.md`，声明这里是方案工作目录，不是业务仓库。

### Finding 3
- 时间：2026-04-22
- 来源：smoke/eval 复核
- 位置：`starter-pack/project/.agents/evals/`、`starter-pack/profiles/full/project/.agents/evals/`
- 结论：eval cases 主要是人工说明，缺少统一 runner 校验结构。
- 影响：长期迭代中 eval 文档可能退化，smoke 对流程回归的约束不足。
- 处理：新增 `run-workflow-evals.sh`，先做可自动化的结构校验，并由 smoke 调用。

### Finding 3.1
- 时间：2026-04-22
- 来源：反向验证
- 位置：`starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结论：删除 `case-05-handoff-continuation.md` 后，当前 runner 仍然通过。
- 影响：必需 eval case 可能被误删，smoke 仍然给出假阳性。
- 处理：在 runner 中固定必需 case id 列表，缺失即失败。

### Finding 4
- 时间：2026-04-22
- 来源：Graphify stale 脚本复核
- 位置：`starter-pack/project/.agents/scripts/graphify-stale-check.sh`
- 结论：当前 stale 判断主要依赖 `REFRESH_METADATA.md` 文件 mtime。
- 影响：metadata 被复制、恢复或 checkout 后 mtime 可能失真，导致 stale 误判。
- 处理：refresh metadata 增加 source snapshot；stale checker 优先按 snapshot 判断，legacy metadata fallback 到 mtime。

### Finding 5
- 时间：2026-04-22
- 来源：project-context 复核
- 位置：`starter-pack/project/.agents/skills/project-context/SKILL.md`
- 结论：full profile hook smoke 失败会写 `workflow-dirty.flag` / `latest-smoke.log`，但 project-context 当前不读取。
- 影响：hook 已经发现 workflow 资产异常时，下一轮 Codex 可能不知道失败原因。
- 处理：把 `workflow-dirty.flag`、`latest-smoke.log`、`workflow-smoke.last` 纳入 project-context 最小读取顺序。

### Finding 6
- 时间：2026-04-22
- 来源：WSL Windows Chrome POC
- 位置：本机环境验证
- 结论：WSL 可以通过 `127.0.0.1:9222` 访问 Windows Chrome DevTools。
- 影响：Windows 宿主机 Chrome 页面回归能力可以抽成可选 profile，不必侵入默认 base/full。
- 处理：新增 `windows-browser-regression` profile，提供显式 start / cdp-check / run / stop。

### Finding 7
- 时间：2026-04-22
- 来源：POC 调试
- 位置：Playwright CDP 连接
- 结论：`connectOverCDP('http://127.0.0.1:9222')` 在当前 Chrome/Playwright 组合下可能因 `/json/version/` 400 失败。
- 影响：如果直接把 HTTP URL 写死进 runner，用户可能误判“WSL 不能控制 Windows Chrome”。
- 处理：runner 先读取 `/json/version` 获取 `webSocketDebuggerUrl`，再用 ws 地址连接。

### Finding 8
- 时间：2026-04-22
- 来源：starter 结构复核
- 位置：`starter-pack/scripts/apply-starter-pack.sh`
- 结论：当前只能选择 `base` 或单个 `full` profile，不支持多个可选 profile 叠加。
- 影响：新增 browser regression profile 后，无法与 `full` 组合。
- 处理：改造 `apply-starter-pack.sh`，支持重复 `--profile` 叠加。

### Finding 9
- 时间：2026-04-22
- 来源：starter 临时应用目录 runtime 实证
- 位置：`starter-pack/profiles/windows-browser-regression/project/.agents/scripts/windows-chrome-start.sh`
- 结论：starter 源模板里的旧版 `windows-chrome-start.sh` 在当前 WSL 调 `powershell.exe` 环境下会触发 `Start-Process` 的 `ArgumentList` 空参数错误。
- 影响：browser regression profile 的结构 smoke 虽然通过，但真实 runtime 启动链路会失败。
- 处理：按真实项目已验证实现回写源模板，不再依赖 Bash `export` 的 `CHROME_*` 环境变量透传到 PowerShell。

## Decisions

### Decision 4
- 决策内容：browser regression 做成独立 profile，不进入默认 base/full，也不改默认 hooks。
- 原因：该能力有明显环境依赖和安全边界，不适合作为所有项目默认能力。
- 备选方案为什么不用：不把 Windows Chrome 回归塞进 base/full 常驻流程。

### Decision 5
- 决策内容：browser regression 用单独 smoke，而不是改写默认 `verify-workflow-smoke.sh` 的执行路径。
- 原因：profile 是可选增强，不该给未启用项目增加默认验证税。
- 备选方案为什么不用：不让未启用 profile 的项目额外跑浏览器回归 smoke。

### Decision 6
- 决策内容：用真实项目已验证通过的 `windows-chrome-start.sh` 实现回写 starter 源模板。
- 原因：问题已经在真实项目里完成根因定位和 runtime 验证，直接复用同一实现风险最低。
- 备选方案为什么不用：不保留依赖 PowerShell 环境变量透传的旧实现。

### Decision 1
- 决策内容：只更新 starter pack 的全局模板，不覆盖当前 Codex Home。
- 原因：用户已要求不破坏现有全局环境；当前 Codex Home 已是较完整版本。
- 备选方案为什么不用：不自动把 starter 反向写入 `/mnt/d/WSL/codex-home`。

### Decision 2
- 决策内容：eval runner 先做结构化自动校验，不伪装成真实 LLM 行为评测。
- 原因：真实 Codex 会话 eval 需要人工或专门 harness；当前最高收益是防止 eval 文件和 smoke 断裂。
- 备选方案为什么不用：不引入复杂自动对话测试框架。

### Decision 3
- 决策内容：Graphify snapshot 只增强 stale 判断，不改变显式 refresh 策略。
- 原因：中大型项目需要图谱可靠性，但自动重建仍会引入耗时和污染。
- 备选方案为什么不用：不接入 Graphify 自动 rebuild hooks。

## Rule candidates
- [x] starter 全局模板应与实际全局跨项目铁律保持语义同步
- [x] 方案仓库根目录必须声明“不是业务仓库”
- [x] eval cases 至少要有自动结构校验
- [x] Graphify stale 判断应优先使用 refresh 时记录的 source snapshot
- [x] 复杂任务触发应使用复合风险条件，不用单纯“3 步”升级
- [x] workflow dirty 状态应进入 project-context 读取入口
- [x] eval runner 必须固定必需 case 列表

### Validation 6
- 命令：临时目录删除 `case-05-handoff-continuation.md` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `missing required eval case: case-05-handoff-continuation.md`
- 结论：必需 eval case 缺失不再被漏掉。

### Validation 7
- 命令：检查 `project-context/SKILL.md` 是否包含 `workflow-dirty.flag` 和 `latest-smoke.log`
- 结果：命中
- 结论：hook smoke 失败或过期可以在下一轮 project-context 中暴露。

### Validation 8
- 命令：检查 `starter-pack/project/AGENTS.md` 是否还包含“需要 3 步及以上才能完成”
- 结果：未命中
- 结论：复杂任务不再只因步骤数升级。

### Validation 9
- 命令：`./starter-pack/scripts/apply-starter-pack.sh --project-dir <tmp> --profile full --profile windows-browser-regression --dry-run`
- 结果：`profiles=full,windows-browser-regression`
- 结论：多 profile 叠加入口可用。

### Validation 10
- 命令：profile-only 与 full+browser 两种临时目录分别执行 `.agents/scripts/verify-windows-browser-regression-smoke.sh`
- 结果：均返回 `Windows browser regression smoke passed`
- 结论：可选 profile 自带 smoke，且可与 full 共存。

### Validation 11
- 命令：profile-only 临时目录比较 `.codex/hooks.json`
- 结果：browser regression profile 不改 hooks
- 结论：该能力未侵入默认 hooks。

### Validation 12
- 命令：在未安装 `playwright` 的临时目录运行 `windows-browser-regression.mjs`
- 结果：输出 `playwright dependency is missing`
- 结论：runner 对依赖缺口有明确提示，不会隐式安装或伪装成功。

### Validation 13
- 命令：starter 临时应用目录运行旧版 `windows-chrome-start.sh --url about:blank`
- 结果：稳定复现 `Start-Process : Cannot validate argument on parameter 'ArgumentList'`
- 结论：starter 源脚本 runtime 风险已实证，不是猜测。

### Validation 14
- 命令：修复后在 starter 临时应用目录执行 `windows-chrome-start.sh --url about:blank` -> `windows-chrome-cdp-check.sh` -> `windows-chrome-stop.sh`
- 结果：成功启动 Windows Chrome、读取 `/json/version`、并停止 CDP Chrome 进程
- 结论：回写后的 starter 源脚本 runtime 链路可用。

### Validation 15
- 命令：修复后在 starter 临时应用目录执行 `windows-chrome-cdp-check.sh --quiet`
- 结果：stop 后非零退出，curl 超时
- 结论：浏览器停止后 9222 未残留可访问的 CDP 会话。

## Validation findings

### Validation 1
- 命令：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 当前规则、Graphify 边界和 eval runner 接入通过。

### Validation 2
- 命令：临时目录执行 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile 叠加后 hooks、dirty checker、stale checker 和 eval runner 能一起工作。

### Validation 3
- 命令：删除临时 eval case 的 `## Expected behavior` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `has Expected behavior` failure
- 结论：eval runner 能捕捉 case 结构退化。

### Validation 4
- 命令：用 fake Graphify 执行 `graphify-refresh.sh --yes src`，再运行 stale checker
- 结果：metadata 含 `Source snapshots`；源码未变更时 fresh；源码变更后 stale 并写入 flag
- 结论：snapshot stale 路径有效。

### Validation 5
- 命令：构造 legacy metadata，不含 `Source snapshots`，metadata mtime 早于源码
- 结果：stale checker 按 fallback mtime 返回 stale
- 结论：旧 metadata 兼容路径仍可用。
