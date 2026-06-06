# Findings

## Active Task
- Active task id: `20260606-workflow-audit-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Release source risk acceptance could be structurally complete but semantically invalid when waiver said `allowed to ship=no`. | `validate-release-artifact-source.py` accepted complete waiver rows without checking allowed-to-ship outcome. | require yes/conditional for risk-accepted source waiver |
| Source manifests were only parsed as JSON. | `validate_packet()` used `json.loads()` only. | require build command, timestamp, artifact sha and changed source files |
| WAIVED matching used substring behavior. | `A1` could match `A10` style check text. | switch to exact token matching in evidence and traceability validators |
| Artifact path existence was not checkable. | PASS rows could cite missing `.agent-state` paths. | add explicit `--require-existing-artifacts` for current runs |
| `external-system` was not always strict for reviewer assessment. | validator strict mode was tied primarily to high/release. | include external-system in strict assessment scope |
| Workflow trace artifact hash only checked format. | `source_sha256` could be any 64 hex value. | compare hash with `progress.md#Workflow Trace` when derived_from declares that source |
| Knowledge Promotion validator did not have strict trigger. | high/release tasks could omit explicit promote/defer/none decision. | add `--strict-trigger` with task/progress context |
| `apply-starter-pack.sh --overwrite` could overwrite project references. | references are business long-term knowledge, not pure workflow overlay. | add `--overwrite-references`; protect existing references by default |
| Root workflow repo lacked context ignore files. | `.agent-state`, cold archives and generated outputs could enter default searches/context packs. | add root `.rgignore`, `.geminiignore`, `.repomixignore`, `.aiderignore` |

## Decisions
| decision | result | reason |
|---|---|---|
| Add hard release-source schema checks | accepted | high release governance benefit, deterministic and low runtime cost |
| Make artifact existence mandatory by default | rejected | would retroactively fail legacy archives; keep explicit flag |
| Protect references during starter sync | accepted | prevents overwriting project knowledge while still allowing explicit replacement |
| Split large review docs now | deferred | major structural refactor risk; current P0/P1 drift fixed by wording and validators |
| Add live multi-agent eval or runner | rejected | outside current request and would add runtime/state complexity |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `validate-release-artifact-source.py` | promote | updated | multi-agent workflow audit | high | release source gate semantics change | stronger source provenance validator |
| `validate-evidence-waivers.py` | promote | updated | multi-agent workflow audit | high | evidence/waiver ledger semantics change | exact waiver matching and optional artifact existence |
| `validate-reviewer-assessment.py` | promote | updated | multi-agent workflow audit | high | reviewer trigger rules change | external-system assessment strictness |
| `validate-workflow-trace-consistency.py` | promote | updated | multi-agent workflow audit | high | Workflow Trace artifact semantics change | hash comparison for derived trace artifact |
| `validate-knowledge-promotion.py` | promote | updated | multi-agent workflow audit | high | knowledge promotion policy changes | strict decision row support |
| `apply-starter-pack.sh` | promote | updated | business project sync defect | high | starter sync semantics change | references protected unless explicitly overwritten |
| root ignore files | promote | updated | context/token audit | high | context pack strategy changes | reduce cold data and generated artifact context noise |
| full code_review/workflow-details split | defer | deferred | current audit | medium | rule density causes measurable task failures | keep as structural debt, not required for current hardening |

## Reboot Facts
- 当前 active task：`20260606-workflow-audit-hardening`。
- 当前阶段：completed.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 文件；不允许改业务项目、Codex Home、部署、commit 或 push。
- 已验证：Python py_compile、shell syntax、workflow eval、base smoke、starter contract 均通过。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
