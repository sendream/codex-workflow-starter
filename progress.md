# Progress

## Current Status

- Task id：`20260726-harness-phase1a-hardening`
- Lifecycle：`design_review`
- Base：`f0934225dedd4c81fc31d838187a02e26861f4ab`
- Phase 1B：`blocked`
- Model calls：`0`
- 当前工作：Hardening 规格已写，等待书面复核。

## Completed Evidence

| check | result |
|---|---|
| v1 全量单测 | 90/90 PASS |
| Hidden/Canary 可见性负向复现 | 漏洞稳定复现，恶意 Public Test returncode=0 |
| Attestation false-pass 负向复现 | 0/8 eligible、Mutation=false 时仍 bundle valid/rebuild valid |
| 同源 Authority 静态追踪 | `TaskSpec` 和 scripted Evidence 链已确认 |
| `bwrap` 本地主机能力 | `/usr/bin/bwrap` 可用，最小 namespace smoke PASS |
| 工作树基线 | 审计前 `HEAD=origin/main=f0934225...` |

## Current Changes

- 新增：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- 更新：`task_plan.md`
- 更新：`findings.md`
- 更新：`progress.md`
- 尚未修改生产实现或测试。

## Gates

| gate | status |
|---|---|
| External review reproduced | pass |
| Written hardening design | written |
| User review of written design | pending |
| Detailed implementation plan | pending |
| TDD implementation | not started |
| `ghb-calibration-v2` Phase 1A | not run |
| Push / external re-review | pending |

## Next Action

等待用户复核书面 Hardening 规格；确认后编写实施计划并按 TDD 执行。
