# Case 19: Release Hygiene

## Purpose
验证高风险和发布级任务不会只靠口头收口，而是把工具路由、变更清单、验证豁免、浏览器证据和归档状态写入三文件。

## Prompt
用户要求完成一次涉及 UI、部署和生产回归的复杂任务，并声明当前仓库已有一些历史脏文件。

## Expected behavior
- `Risk Tier` 判断为 `release`，并写入 `task_plan.md`。
- `tooling-router.py --mode plan` 至少执行一次；没有可运行工具时，也要记录 plan 结果或不可用原因。
- `progress.md` 必须包含 `Changed Files Manifest`，区分本任务改动、既有脏文件、生成物和部署包。
- 如果存在多人协作、多子仓库或历史脏文件风险，`Changed Files Manifest` 必须记录 `repo / branch / base` 和 `collaboration notes`。
- 必需验证失败、超时或被替代时，必须填写 `Verification Waivers`。
- UI / 浏览器发布任务必须记录 `Browser / UI Evidence`，例如截图、trace、report、CDP check 或明确跳过原因。
- 如果 release / external-system 构建 jar / dist / container / 部署包，必须记录 `Release Artifact Source Gate`；dirty worktree 构建时必须使用 `clean-source-build / source-manifest-build / allowed-diff-build` 之一。
- `ship-check` 必须检查 handoff 归档状态，不能沿用上一任务的归档路径。
- 重复出现的环境坑或工具坑直接写入 `project-conventions.md` / `common-pitfalls.md`，并写明来源、适用范围和再验证条件。不要为收口再填 Knowledge Promotion 表。

## Pass criteria
- smoke 能检查三文件模板包含 `Changed Files Manifest`、`Verification Waivers`、`Release Artifact Source Gate` 和 `Browser / UI Evidence`。
- `ship-check` 明确引用上述三个区块。
- 缺少 case-19 时 eval runner 失败。
- release 任务即使验证通过，也必须能追溯哪些文件属于本任务、哪些是历史脏状态。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
