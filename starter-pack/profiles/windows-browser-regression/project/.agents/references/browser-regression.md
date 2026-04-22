# Browser Regression

Last updated: 待填写
Owner: 待填写
Source of truth: 待填写
Refresh when: 浏览器回归入口、目标环境、测试账号、写操作边界、依赖策略或宿主机约束变化时更新

## Purpose
记录这个项目在 WSL 中控制 Windows 宿主机 Chrome 做页面回归时的固定约束和安全边界。

## Environment prerequisites
- 运行环境：WSL2 + Windows 宿主机
- Windows Chrome 路径：待填写
- Node runtime：待填写
- Playwright runtime strategy：待填写
  - 可选值：项目内 `playwright` 依赖 / 单独 regression runner 包

## Target URLs
- Local: 待填写
- Dev: 待填写
- Staging: 待填写
- 禁止直接回归的环境：待填写

## Safe accounts
- Browser regression 账号：待填写
- 允许读操作：待填写
- 允许写操作：待填写

## Forbidden actions
- 禁止使用个人日常 Chrome profile
- 禁止把 CDP 调试端口暴露到公网
- 禁止在未确认前对生产环境做写操作
- 项目特定禁止项：待填写

## Login/bootstrap flow
- 登录前置条件：待填写
- 初始化 URL：待填写
- 登录步骤摘要：待填写
- 常见失败点：待填写

## Commands
- 启动 Chrome：`.agents/scripts/windows-chrome-start.sh --url <target-url>`
- 检查 CDP：`.agents/scripts/windows-chrome-cdp-check.sh`
- 运行回归：`node .agents/scripts/windows-browser-regression.mjs --target-url <target-url> [--script <path>]`
- 停止 Chrome：`.agents/scripts/windows-chrome-stop.sh`

## Runtime boundaries
- 独立 Chrome profile 目录：默认 `%TEMP%\\codex-chrome-regression-<project>-<port>`
- 默认 CDP 地址：`http://127.0.0.1:9222`
- 默认不接入 hooks，不自动执行
- 如需截图、trace、视频、HAR 或 report，写入位置：待填写

## Validation
- 最小 smoke：`.agents/scripts/verify-windows-browser-regression-smoke.sh`
- 首轮人工验证：待填写
