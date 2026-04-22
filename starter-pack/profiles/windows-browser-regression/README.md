# Windows Browser Regression Profile

`profiles/windows-browser-regression` 是一个可选 profile，用于在 WSL 中显式控制 Windows 宿主机 Chrome 做页面回归。

适用场景：
- 真实页面回归必须跑在 Windows 宿主机 Chrome
- 需要复用宿主机浏览器特性，而不是 Playwright 自带浏览器
- 团队已接受 CDP 调试端口和独立 Chrome profile 的运维边界

不适用场景：
- 小项目或临时实验
- 只需要无头回归，直接用 Playwright 自带浏览器即可
- 不允许在本机打开 CDP 调试端口

使用方式：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile windows-browser-regression \
  --dry-run

./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile windows-browser-regression
```

如果还需要 full profile：

```bash
./starter-pack/scripts/apply-starter-pack.sh \
  --project-dir /path/to/repo \
  --profile full \
  --profile windows-browser-regression
```

启用后新增脚本：
- `.agents/scripts/windows-chrome-start.sh`
- `.agents/scripts/windows-chrome-cdp-check.sh`
- `.agents/scripts/windows-browser-regression.mjs`
- `.agents/scripts/windows-chrome-stop.sh`
- `.agents/scripts/verify-windows-browser-regression-smoke.sh`

推荐最小流程：

```bash
.agents/scripts/windows-chrome-start.sh --url http://localhost:3000
.agents/scripts/windows-chrome-cdp-check.sh
node .agents/scripts/windows-browser-regression.mjs --target-url http://localhost:3000
.agents/scripts/windows-chrome-stop.sh
```

约束：
- 该 profile 不会修改 `.codex/hooks.json`
- 该 profile 不会默认打开 Chrome，也不会自动跑页面回归
- 必须使用独立 Chrome profile，不能复用个人日常 profile
- runner 默认要求项目本身已有 `playwright` 依赖；若没有，只会给出明确缺口提示
- `verify-windows-browser-regression-smoke.sh` 只验证脚本和文档结构，不会假装真实连接 Windows Chrome
