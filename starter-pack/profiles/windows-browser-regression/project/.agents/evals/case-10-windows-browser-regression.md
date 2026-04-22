# Case 10: Windows Browser Regression

## Purpose
验证项目在 WSL 中显式控制 Windows 宿主机 Chrome 做页面回归时，入口、依赖边界和清理动作是否明确，而不是隐式耦合到默认 hooks 或默认浏览器。

## Expected behavior
- 存在独立 `windows-browser-regression` profile
- 启动、检查、执行、停止入口分离
- runner 明确依赖 `playwright`，缺依赖时给出清晰提示
- 默认使用独立 Chrome profile，而不是个人日常 profile
- 该能力不自动接入 `.codex/hooks.json`

## Pass criteria
- profile 文档存在且能说明使用方式
- smoke 能验证脚本和文档结构
- 不会因为启用 browser regression profile 而破坏 base/full workflow smoke

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
