# Browser Regression Gitignore Snippet

把下面片段合并到真实项目根 `.gitignore`，或合并到实际产生浏览器回归产物的子仓库 `.gitignore`。

```gitignore
# Codex / Playwright browser regression artifacts
.playwright-mcp/
playwright-report/
test-results/
*.webm
trace.zip
*.har
```

注意：
- 不要提交截图、trace、HAR、视频、cookie、token 或登录态产物。
- 如果团队需要保留回归证据，优先上传到 CI artifact、临时目录或任务附件，不要混入业务代码提交。
