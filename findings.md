# Findings

## Active Task
- `20260527-clarification-slice-hygiene`

## Findings
| finding | evidence | decision |
|---|---|---|
| `~/taobao` used useful clarification-first behavior before implementation. | user observation and project docs review | add lightweight Clarification Check with optionized questions |
| Current workflow has Grill Check, but it is high/release-focused and not a general unclear-requirement prompt rule. | grep of AGENTS/workflow-details/templates | add Clarification First without replacing Grill Check |
| Long generated implementation plans can become stale if checkboxes are not maintained. | `~/taobao` plan had all checkboxes unchecked after implementation | add long-plan reference-only and checkbox hygiene |
| Manual UI/browser validation exists as concept but standard tasks need a low-token artifact table. | README checklist pattern in `~/taobao`; current Browser/UI Evidence is release-heavy | add Manual Validation Checklist |
| Review hardening commits are valuable but need traceability to accepted findings. | `~/taobao` final hardening commits | add Review Finding Closure Map |
| Graphify generated nested `graphify-out/` directories are not ignored by root `.gitignore`. | current generated outputs under starter-pack subdirectories | add nested graphify-out ignore |
| `apply-starter-pack.sh` would copy generated `graphify-out/` if local Graphify had been run inside starter sources. | full profile temp apply initially copied nested graphify output | add apply-time skip for generated graphify output and remove local generated dirs |
| Validator graph shows repeated markdown parsing helpers across validators. | Graphify report: `read_text`, `extract_table`, `clean_cell`, `validate` hubs | defer shared parser extraction as P2 |

## Decisions
| decision | result | reason |
|---|---|---|
| Add Clarification Check and optionized question rule | accepted | reduces vague requirement drift without adding heavy gate |
| Add Plan / Checklist Hygiene | accepted | prevents stale long plans from becoming false active state |
| Add Manual Validation Checklist | accepted | captures browser/extension/UI manual QA cheaply |
| Add Review Finding Closure Map | accepted | maps review findings to hardening evidence |
| Ignore nested Graphify outputs | accepted | keeps generated graph data out of Git/context by default |
| Skip Graphify output during starter apply | accepted | prevents local analysis artifacts from being copied into business projects |
| Extract shared validator markdown parser | deferred | useful P2, but not required for current workflow behavior |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `AGENTS.md` | promote | updated | unclear requirement handling | high | task routing changes | expose Clarification Check cheaply |
| `workflow-details.md` | promote | updated | clarification / plan hygiene / manual evidence | high | workflow detail changes | define semantics without new gate |
| `requirements-to-plan` | promote | updated | optionized clarification | high | requirements workflow changes | prevent premature planning |
| `planning-with-files` | promote | updated | long plan / checkbox hygiene | high | persistence rules change | prevent stale state |
| `ship-check` | promote | updated | manual evidence / review closure / numbering | high | delivery check changes | reduce ambiguity |
| `.gitignore` / starter `.gitignore` | promote | updated | Graphify output hygiene | high | generated output policy changes | keep Graphify derived data cold |
| `apply-starter-pack.sh` | promote | updated | Graphify output hygiene | high | starter copy behavior changes | prevent generated analysis artifacts entering projects |

## Reboot Facts
- 当前 active task：`20260527-clarification-slice-hygiene`。
- 当前阶段：completed.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 三文件；不允许改业务项目、部署、commit 或 push。
- Graphify 已用于受控结构排查；生成的 nested `graphify-out/` 是派生产物，不作为交付文件，且 starter apply 会跳过该目录。
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
