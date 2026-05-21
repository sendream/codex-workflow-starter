# Findings

## Active Task
- `20260521-workflow-overlay-boundary-kxslyy-recovery`

## Findings
| finding | evidence | decision |
|---|---|---|
| “Do not upload workflow files” could be interpreted as deleting local `AGENTS.md` / `.agents` / three files. | kxslyy context-loss report and missing/old workflow state | add local workflow overlay boundary rule and validator |
| Business delivery needed a staged/package boundary distinct from local workflow availability. | kxslyy workflow overlay sync and `.git/info/exclude` inspection | require local exclude / `git rm --cached`, not worktree deletion |
| kxslyy root three files could drift from current work after workflow cleanup. | active migration validator target run | rewrite current active task and archive prior snapshots |
| Project-specific references must retain both generic starter smoke anchors and kxslyy facts. | first kxslyy smoke failed on missing generic reference headings | append required generic sections without removing kxslyy facts |

## Decisions
| decision | result | reason |
|---|---|---|
| Add `validate-workflow-overlay-boundary.py` | accepted | makes overlay staging/deletion a deterministic check |
| Push/delivery cleanup should exclude workflow overlay, not delete it | accepted | preserves future Codex/Gemini sessions while keeping business commits clean |
| Keep workflow overlay ignored in kxslyy local exclude | accepted | local workflow state is not default business source |
| Preserve kxslyy project-specific `project-conventions.md` and `common-pitfalls.md` | accepted | starter-pack sync must not erase learned project knowledge |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `AGENTS.md` overlay boundary | promote | updated | kxslyy cleanup failure mode | high | delivery boundary policy changes | prevent deleting local workflow overlay |
| `ship-check` overlay validation | promote | updated | kxslyy commit/push risk | high | push gate changes | block staged workflow overlay/deletions |
| `validate-workflow-overlay-boundary.py` | promote | created | kxslyy workflow recovery | high | overlay file set changes | deterministic boundary check |
| `case-43-workflow-overlay-boundary.md` | promote | created | workflow regression | high | overlay policy changes | prevents rule drift |

## Reboot Facts
- 当前 active task：`20260521-workflow-overlay-boundary-kxslyy-recovery`。
- 当前阶段：completed。
- 已完成：starter-pack overlay boundary validator/rules/evals/docs, kxslyy workflow overlay sync, kxslyy root active task recovery, kxslyy project references restored with smoke-required anchors.
- 后续触发：业务项目 commit/push/delivery cleanup 前，先运行 overlay validator + staged-only dirty classifier；不要删除本地 workflow overlay。
