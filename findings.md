# Findings

## Active Task
- Active task id: `20260531-agent-harness-etclovg-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Tool execution approval was too registry-driven. | `tooling-router.py` only blocked execution when `Approval` was marked required. | derive approval requirement from write scope / network / sandbox too |
| Sensitive command guard had a documented CLI path that the script did not support. | `validator-map.md` referenced `--strict -- <command>` while script only expected hook JSON stdin. | add CLI mode while keeping hook compatibility |
| Full profile pre-bash guard could be skipped by hook lock contention. | `hook-dispatch.sh` acquired global lock before delegating `pre-bash`. | run pre-bash guard before lock |
| Release source strict trigger trusted self-reported `Artifact` too much. | A task could mention release package in plan while gate said `Artifact=not-needed`. | scan task/progress artifact signals outside the gate section |
| Release source signal was too broad after first hardening. | Generic evidence wording such as `artifact` could trigger release artifact source gate for non-build release tasks. | remove generic artifact/package signal and lock both positive and negative fixtures in Python behavior runner |
| Evidence PASS allowed weak summaries. | `supplemental evidence=command` without artifact could pass. | require replayable artifact/manifest/API/screenshot/trace path or explicit manual note |
| Evidence artifact column was still too permissive. | `artifact=pytest passed locally` could be treated as evidence. | require path/manifest/marker/sha-like evidence in either evidence column |
| Active task id needed to be canonical. | `Task ID` can be a business tracker and should not be the only migration anchor. | add template field and validator priority for `Active task id` |
| Active task validator kept Task ID as fallback. | Task ID-only fixtures could pass as active task id. | remove Task ID active-id fallback and add negative behavior fixture |
| Overlay boundary required file list lagged behind workflow growth. | New validators/ignore files were not in overlay validator required set. | expand required overlay files and local exclude patterns |
| Multi-agent acceptance found release evidence zip false-positive. | `validate-release-artifact-source.py` treated ordinary `.agent-state/.../evidence.zip` as an artifact build signal. | make archive extension detection context-sensitive and add evidence zip negative fixture |
| Multi-agent acceptance found root traceability semantic drift. | AHE-A6 active id evidence was mapped to overlay scenario AHE-S5; AHE-S6 was defined but not independently mapped. | add AHE-S7 and split AHE-S6 into Verification Matrix / Final Evidence Ledger |
| Multi-agent acceptance found approval policy coverage gap. | `remote` is protected in tooling-router but was not included in the behavior eval approval loop. | add `remote` to high-permission approval behavior fixture |
| Multi-agent acceptance found Python cache pollution. | `py_compile` produced untracked `__pycache__` directories under starter project scripts/evals. | ignore Python cache artifacts and remove generated cache directories |

## Decisions
| decision | result | reason |
|---|---|---|
| Add persistent memory/runtime from Agent Harness patterns | rejected | would create a second state source; current workflow should stay repo-local and deterministic |
| Add hard runtime multi-agent system | rejected | not needed for this defect class; deterministic gates were the weak point |
| Tighten validators and behavior evals | accepted | converts review findings into machine-enforced regression cases |
| Persist this run's validation logs into `.agent-state` | deferred | useful later, but this pass already ran validation; progress records command/manual evidence and no release artifact is involved |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `tooling-router.py` | promote | updated | Agent Harness execution-boundary review | high | tooling policy fields change | deterministic approval enforcement |
| `sensitive-command-guard.py` | promote | updated | validator-map mismatch | high | sensitive guard CLI/hook semantics change | closes documented command gap |
| full `hook-dispatch.sh` | promote | updated | pre-bash guard skip finding | high | hook dispatch order changes | prevents sensitive guard bypass under lock |
| `validate-release-artifact-source.py` | promote | updated | release-source trigger weakness | high | artifact source gate changes | prevents not-needed self-report bypass |
| `validate-evidence-waivers.py` | promote | updated | evidence PASS weakness | high | Final Evidence Ledger semantics change | blocks weak PASS evidence |
| `validate-active-task-migration.py` and templates | promote | updated | active task id ambiguity | high | task identity fields change | keeps business Task ID separate |
| `validate-workflow-overlay-boundary.py` / ignores | promote | updated | overlay boundary drift | high | workflow overlay file set changes | protects local overlay from leak/delete |
| eval/smoke fixtures | promote | updated | regression protection | high | validator behavior changes | keeps negative cases executable |
| `.gitignore` / starter project `.gitignore` | promote | updated | multi-agent acceptance pycache finding | high | Python verification commands are used | prevents generated Python cache from polluting git status |

## Reboot Facts
- 当前 active task：`20260531-agent-harness-etclovg-hardening`。
- 当前阶段：completed.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 三文件；不允许改业务项目、Codex Home、部署、commit 或 push。
- 当前范围：tooling router, sensitive guard, full hook dispatch, evidence/release/active/overlay validators, templates, ignore files, eval/smoke, root three files.
- 禁止项：不新增 runtime，不默认多 agent 编队，不引入 persistent memory DB，不让外部模型默认 policy-auto。
- 下一步验证：not-needed unless more edits are requested; py_compile, shell syntax, sensitive guard CLI, Python behavior runner, base smoke, workflow evals, and full profile smoke passed.
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
