# Progress

## Current Status
- 当前阶段：已完成，等待用户确认是否提交或同步真实项目
- 最后更新时间：2026-04-22
- 当前 owner：Codex
- 当前负责事项：windows-browser-regression 可选 profile

## Summary
已把 WSL 控制 Windows 宿主机 Chrome 的能力抽成可选 `windows-browser-regression` profile。该 profile 显式启用、可与 `full` 叠加、不侵入默认 base/full；本轮又实证验证了 starter 源脚本 runtime 风险，并把修复回写到方案仓库。

## Completed
- [x] 复核当前实际全局 AGENTS 与 starter 全局模板差异
- [x] 确认方案仓库根目录缺少 `AGENTS.md`
- [x] 确认 eval cases 缺少统一 runner
- [x] 确认 Graphify stale checker 需要 snapshot 增强
- [x] 更新本轮三文件
- [x] 同步 `starter-pack/global/AGENTS.md`
- [x] 新增方案仓库根 `AGENTS.md`
- [x] 新增 `.agents/scripts/run-workflow-evals.sh`
- [x] base/full smoke 接入 eval runner
- [x] Graphify refresh metadata 增加 `Source snapshots`
- [x] stale checker 优先使用 snapshot，legacy metadata fallback 到 mtime
- [x] README、project conventions、pitfalls、bootstrap checklist 同步更新
- [x] 完成正向、反向和脚本语法验证
- [x] 复现 eval runner 缺必需 case 仍通过的问题
- [x] 复核 project-context 缺 workflow dirty 读取的问题
- [x] 复核复杂任务“3 步”触发偏宽的问题
- [x] 收紧复杂任务触发条件
- [x] project-context 暴露 `workflow-dirty.flag` / `latest-smoke.log`
- [x] eval runner 固定 case-01 到 case-06 必需存在
- [x] base/full smoke 增加减重与可见性检查
- [x] Graphify references 记录 hash/commit 后续升级方向
- [x] README 增加开发过程减重原则
- [x] 完成 WSL -> Windows Chrome -> CDP -> Playwright POC
- [x] 确认 `127.0.0.1:9222` 在 WSL 中可访问 Windows Chrome DevTools
- [x] 确认 runner 应优先使用 `webSocketDebuggerUrl`
- [x] 确认 `apply-starter-pack.sh` 需要支持多 profile 叠加
- [x] `apply-starter-pack.sh` 支持重复 `--profile`
- [x] 新增 browser regression profile README、reference、eval、smoke
- [x] 新增 Windows Chrome start / cdp-check / run / stop 脚本
- [x] base `project-context` 和 checklist 增加 browser regression 可选入口
- [x] 完成 base、full、browser-only、full+browser 验证
- [x] 在 starter 临时应用目录复现旧版 `windows-chrome-start.sh` 的 PowerShell `ArgumentList` 空参数 bug
- [x] 把已在真实项目验证通过的 start 脚本修复回写到 starter 源模板
- [x] 完成 starter 临时应用目录的 `start -> cdp-check -> stop` runtime 验证

## Validation

### 已验证
- 命令 / 测试：读取 `/mnt/d/WSL/codex-home/AGENTS.md`
- 结果：当前全局规则包含工程标准、Superpowers plugin 权威来源、Done means 等
- 结论：starter 全局模板应同步这些跨项目铁律

- 命令 / 测试：`diff -u /mnt/d/WSL/codex-home/AGENTS.md starter-pack/global/AGENTS.md`
- 结果：无输出
- 结论：starter 全局模板已与当前全局模板一致

- 命令 / 测试：脚本语法检查
- 结果：`bash -n graphify-refresh.sh`、`sh -n graphify-stale-check.sh`、`sh -n run-workflow-evals.sh`、base/full smoke 语法检查均返回 0
- 结论：脚本语法通过

- 命令 / 测试：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 验证通过

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile 验证通过

- 命令 / 测试：`sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结果：`Workflow evals passed`
- 结论：eval case 结构校验通过

- 命令 / 测试：删除临时 eval case 的 `## Expected behavior` 后运行 eval runner
- 结果：按预期失败
- 结论：eval runner 能捕捉结构退化

- 命令 / 测试：fake Graphify refresh + snapshot stale/fresh
- 结果：metadata 记录 `Source snapshots`；未变更 fresh；源码变更后 stale
- 结论：snapshot stale 路径有效

- 命令 / 测试：legacy metadata fallback
- 结果：无 snapshot 且源码晚于 metadata 时 stale
- 结论：旧 metadata 兼容路径有效

- 命令 / 测试：`git diff --check`
- 结果：无输出
- 结论：无 whitespace error

- 命令 / 测试：临时目录删除 `case-05-handoff-continuation.md` 后运行 `run-workflow-evals.sh`
- 结果：按预期失败，输出 `missing required eval case: case-05-handoff-continuation.md`
- 结论：eval runner 能捕捉必需 case 缺失

- 命令 / 测试：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base starter pack 减重与可见性检查通过

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile hooks 与减重规则叠加后验证通过

- 命令 / 测试：full profile 临时目录运行 `hook-dispatch.sh stop`
- 结果：`stdout_size=0 stderr_size=0`
- 结论：hook stdout 协议仍未被破坏

- 命令 / 测试：检查 `starter-pack/project/AGENTS.md`
- 结果：不再包含 `需要 3 步及以上才能完成`
- 结论：复杂任务触发不再只看步骤数

- 命令 / 测试：Windows Chrome POC
- 结果：WSL 中可访问 `http://127.0.0.1:9222/json/version`，并成功通过 ws 地址连接后读取页面标题与文本
- 结论：browser regression profile 技术路径成立

- 命令 / 测试：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base 模板未被 browser regression 改造破坏

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile windows-browser-regression` 后运行 base smoke + browser regression smoke
- 结果：`Smoke passed` + `Windows browser regression smoke passed`
- 结论：browser-only 路径可用

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full 仍单独可用

- 命令 / 测试：临时目录 `apply-starter-pack.sh --profile full --profile windows-browser-regression` 后运行 full smoke + browser regression smoke
- 结果：`Smoke passed` + `Windows browser regression smoke passed`
- 结论：full + browser regression 叠加可用

- 命令 / 测试：browser-only 临时目录对比 `.codex/hooks.json`
- 结果：无差异
- 结论：browser regression profile 不修改默认 hooks

- 命令 / 测试：未安装 `playwright` 的临时目录运行 `windows-browser-regression.mjs`
- 结果：输出 `playwright dependency is missing`
- 结论：runner 对依赖边界提示明确

- 命令 / 测试：starter 临时应用目录运行旧版 `windows-chrome-start.sh --url about:blank`
- 结果：复现 `Start-Process` 的 `ArgumentList` 空参数错误，随后 CDP 端口未就绪
- 结论：starter 源模板原实现确有 runtime 风险

- 命令 / 测试：修复后在 starter 临时应用目录执行 `windows-chrome-start.sh --url about:blank` -> `windows-chrome-cdp-check.sh` -> `windows-chrome-stop.sh`
- 结果：成功拿到 `/json/version` 并正常停止进程
- 结论：starter 源模板已与真实项目验证通过的实现对齐

- 命令 / 测试：修复后在 starter 临时应用目录执行 `windows-chrome-cdp-check.sh --quiet`
- 结果：stop 后非零退出，curl 超时
- 结论：停止后不会残留可访问的 CDP 会话

- 命令 / 测试：`git diff --check`
- 结果：无输出
- 结论：无 whitespace error

### 未验证
- 内容：真实业务项目 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- 原因：本轮只在 starter pack 和方案仓库中实现可选 profile
- 风险：真实项目尚未获得 `windows-browser-regression` profile，除非后续显式同步

## Handoff
- 当前阶段：已完成，等待用户确认是否提交或同步真实项目
- 已完成：POC、profile、apply 脚本、多路径验证
- 已完成：POC、profile、apply 脚本、多路径验证、starter 源脚本 bug 实证与修复回写
- 正在做：无
- 下一步：如用户确认，可提交方案仓库；如需进一步降低 runtime 回归风险，可再评估是否加入可选 runtime smoke
- 必须先读的文件：`AGENTS.md`、`task_plan.md`、`findings.md`、`starter-pack/README.md`
- 当前最大风险：默认 profile smoke 仍不自动替代真实 Windows Chrome runtime 连通性验证
