# Findings

## Confirmed Facts
| fact | evidence | impact |
|---|---|---|
| 普通 push 失败不是权限问题 | `ssh -T git@github.com` 返回已认证；`git push origin main` 报 `fetch first` | 不能用换 key 解决 |
| 远端 `main` 已经前进到 `ef7c89526dc993380b69296aa18a18b78e61fb9b` | `git ls-remote --heads origin main` | 本地 `origin/main` 之前是 stale |
| 默认 GitHub 传输入口不稳定 | fetch/clone 在 pack 阶段超时或 `early EOF` | 需要换稳定传输入口再 fetch |
| `127.0.0.1:7897` 按 SOCKS5 可访问 GitHub | `curl --proxy socks5h://127.0.0.1:7897 -I https://github.com` 成功 | 可作为 Git SSH ProxyCommand |
| 仓库级 `core.sshCommand` 使用 SOCKS5 后 fetch 成功 | `git fetch origin main:refs/remotes/origin/main` 成功 | 根因修复不需要改全局 SSH |
| 本地 `main` 与远端 `main` 是真实分叉 | `git status` 显示 ahead/behind；merge 出现冲突 | 必须合并，不能直接 push |

## Root Cause
`main` 推送失败有两个叠加原因：
- 远端 `main` 有本地没有的提交，普通 push 被 GitHub 拒绝是正确保护。
- 当前环境默认代理/SSH 入口对 Git pack 传输不稳定，导致一开始无法 fetch 远端提交并完成合并。

## Decisions
| decision | reason |
|---|---|
| 不使用 force push | 会覆盖远端未知提交，不符合安全边界 |
| 不修改全局 `~/.ssh/config` | 本次问题只需修复当前仓库，避免影响其他仓库 |
| 使用仓库级 `core.sshCommand` | 可稳定 fetch/push，影响范围最小 |
| 合并远端 `main` 而不是重置 | 保留本地与远端双方历史 |

## Knowledge Promotion
| item | promote to | decision |
|---|---|---|
| WSL 环境中 `127.0.0.1:7897` 可能是 SOCKS5 而非 HTTP 代理 | common-pitfalls / project-conventions | 暂不写入 starter 模板；这是本机环境事实 |
| GitHub push rejected `fetch first` 必须先确认远端 head，不得 force push | global/project AGENTS | 已有安全规则覆盖，无需新增 |

## Open Risks
- merge 冲突已按“保留本地后续治理增强”机械消解，需要通过 smoke/eval/contract 验证防止漏掉远端 tooling-router 合同。
- 仓库级 `core.sshCommand` 依赖本机 `127.0.0.1:7897` SOCKS5 入口；如果代理关闭，后续 GitHub 访问会失败，但不会影响仓库内容。
