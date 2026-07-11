# Findings

## Active Task
- Active task id: `20260710-harness-modularization-p0-p2`

## Context
- Four read-only pre-review agents independently audited closeout/verification, context/parser contracts, observability/evolution, and platform compatibility.
- The approved design keeps this repository a low-dependency starter-pack; modularization is static and report-oriented, not runtime conversion.

## Confirmed Findings
| id | finding | disposition |
|---|---|---|
| F1 | Complex selection always loads the 122,504-byte `workflow-details.md`; standard must-read is about 37k tokens against a 12k budget. | Split canonical details into bounded modules; compatibility index only. |
| F2 | Context smoke omits the real details file, so missing files count as zero and produce a false green. | Test against real starter and fail closed on missing required files. |
| F3 | Base smoke/eval/full/self-check/CI recursively repeat expensive suites. | One owner per suite; wrappers delegate without replaying child suites. |
| F4 | Submitted root state remained active/pending; root-state validation failed but CI did not run it. | Add explicit source-closeout mode and CI delegation; keep pre-commit `--all` compatible. |
| F5 | Section/table/result helpers are duplicated across many validators; table parser migration is only partial. | Add focused shared document/result libraries and migrate only high-risk consumers in this task. |
| F6 | Editable outcome text can produce `keep` without a valid evidence artifact. | Require valid attributed manifest for outcome-positive signals. |
| F7 | Run manifests lack component/candidate/phase/epoch attribution; all successful runs are misattributed to evidence governance. | Add optional strict `workflow_attribution`; preserve v1 manifests. |
| F8 | Registry mixes architecture, mechanism, and cost signal; `flow-tax` is incorrectly modeled as a component. | Separate architecture modules, mechanisms, and signal classes. |
| F9 | Evolution stops at candidate/report; no validated pilot/adoption/rollback linkage exists. | Add derived evidence-chain contract and structural validator, explicit-run only. |
| F10 | GNU-only date/stat paths break macOS stale-lock and Graphify freshness behavior. | Shared POSIX shell helper and BSD/GNU fixtures. |
| F11 | Legacy dirty/stale flags can permanently retrigger or override current results; legacy-runs dry-run writes into the source tree. | Current-result precedence and truly read-only temp manifest. |
| F12 | Source closeout could accept working-tree wording that was not committed at HEAD. | Bind submitted-state validation to root files at HEAD and cover committed/uncommitted transitions. |
| F13 | A mutable legacy allowlist could silently expand compatibility exemptions. | Pin the legacy allowlist digest in source self-check. |
| F14 | Explicit low/visible routing and split state budgets could hide an already-active high-risk task or aggregate overage. | Prevent risk/scope downgrade and budget the three active state files as one required stage. |
| F15 | Markdown fenced examples could leak into validators through false close delimiters, including four-space indentation. | Centralize fence-aware parsing with CommonMark-compatible 0-3-space delimiter bounds and regression fixtures. |
| F16 | Evolution evidence could cite unbound candidate results or roll back to the candidate itself. | Require command-produced candidate-result artifacts, exact argv bindings, adoption history, and a distinct rollback target. |
| F17 | Held-out metadata aliases, including plural/reordered public benchmark wording, could evade the declaration-only guard. | Normalize public/advisory benchmark concepts and cover singular/plural/reordered forms. |
| F18 | Missing Git binaries and linked-worktree excludes could crash rollback or authorize an unverifiable external write. | Treat Git as optional for ordinary apply/rollback and fail closed for external linked-worktree excludes. |
| F19 | Submitted root state referenced ignored `.agent-state` reviewer artifacts, so a clean CI checkout could not satisfy strict source closeout. | Keep active reviewer packets strict, but allow submitted/archived packet compaction only with a tracked durable summary, pass verdict, resolved disposition, and prior packet validator success. |

## Existing Correct Boundaries
- Base hooks remain empty; full profile is opt-in.
- Full smoke owns base smoke when invoked directly.
- Post-commit validator already detects stale wording.
- Shared `markdown_table.py`, report-only registry, held-out metadata boundary, and structure-vs-outcome signal split are foundations to extend, not replace.
- Graphify remains explicit/legacy; CodeGraph remains project-level explicit read-only capability.

## Decisions
- Use seven bounded canonical detail modules under `.agents/references/workflow/`; measured module sizes stay near 2.5k-5.9k estimated tokens, unlike four larger files that would still exceed the standard budget when combined with `AGENTS.md`.
- Keep `workflow-details.md` as a compatibility index with legacy H2 anchors; no cross-file runtime redirect mechanism.
- Add shared parsing/result APIs without changing all validators at once.
- Add an `assist` hook preset through manifest/render selection, not a third copied overlay.
- Implement P2 as schema, validator, fixtures, and explicit artifacts only; private samples and answers remain outside starter-pack.
- Treat reviewer findings as hypotheses until main-agent reproduction; all 29 deduplicated accepted findings now have deterministic regression coverage, and three final narrow reviewers returned PASS.

## Submission

- Implementation commit: `763b51c` (`Modularize workflow harness and evolution contracts`).
- Source task archive: `.agents/tasks/20260710-harness-modularization-p0-p2/`.
- Authorized follow-up: push source commits, synchronize known business projects without overwriting project knowledge or active task state, and audit every target.

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/harness-components.md` | promote | updates | updated | confirmed source audit + pre-review | high | component contract changes | `starter-pack/project/.agents/references/harness-components.md` | separated architecture modules, mechanisms, and signal classes / current task |
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | context budget evidence | high | routing/detail module changes | `starter-pack/project/.agents/references/workflow-details.md` | converted to compatibility index and canonical module pointers / current task |
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | updated | implementation | high | validator set changes | `starter-pack/project/.agents/references/validator-map.md` | indexed source-closeout, portability, and evolution validators / current task |
