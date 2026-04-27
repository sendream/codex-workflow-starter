# Findings

## Confirmed Facts
| fact | evidence | impact |
|---|---|---|
| 当前 workflow skill 是 repo-local | `starter-pack/project/.agents/skills/*/SKILL.md` | 应随项目版本走，不安装为全局 skill |
| Codex 内置 `$skill-creator` 提供 skill 制作规范和 quick validation 思路 | `/mnt/d/WSL/codex-home/skills/.system/skill-creator/SKILL.md` | 可作为新增/修改 skill 的 authoring 入口 |
| starter-pack 不能依赖固定 Codex Home 路径 | 多项目模板需要可复制到任意项目 | 需要本地 validator 保证基础合同 |

## Decisions
| decision | reason |
|---|---|
| 保持 `.agents/skills/` 为项目本地 workflow skill | 避免全局污染和版本漂移 |
| 新增/大改 skill 时优先使用 `$skill-creator` | 对齐 Codex 官方 skill 制作原则 |
| 新增 `validate-local-skills.py` | 让 starter-pack 不依赖本机 Codex Home 路径也能验证 |
| 不复制 Superpowers 或 Codex Home skill 到项目 | 外部 skill 由运行时/plugin 管理，starter-pack 只维护本地 workflow skill |

## Knowledge Promotion
| item | promote to | decision |
|---|---|---|
| repo-local skill authoring policy | `starter-pack/project/AGENTS.md` | 已加入 |
| skill 制作入口和验证命令 | `starter-pack/README.md` | 已加入 |
| skill authoring 回归 | eval/smoke | 已加入 case-21 和 smoke 断言 |

## Open Risks
- 本地 validator 只做硬合同校验，不替代 `$skill-creator` 对 skill 设计质量的判断。
- 如果未来新增跨项目开发 skill，应另走 Codex Home/global skill 路径，而不是塞进 starter-pack project skill。
