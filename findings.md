# Findings

## Active Task
- Active task id: `20260612-quant-pilot-closeout-hardening`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| QP-F1 | quant showed HEAD/origin already pushed while root three files still retained stale pre-commit status wording. | S1 | accepted-verified | Added explicit post-commit closeout validator; it does not overload normal pre-commit closeout. |
| QP-F2 | `validate-task-closeout.py` passed because it validated referenced browser smoke run, not the active Run ID declared in task_plan. | S1 | accepted-verified | Declared Run IDs are now included in closeout run manifest validation. |
| QP-F3 | Verification Matrix can remain `pending/planned` while Final Evidence Ledger is PASS. | S2 | accepted-verified | Traceability validator now rejects matrix/ledger status drift. |
| QP-F4 | Docs/tests can keep asserting future-work wording after a capability is implemented. | S2 | accepted-verified | Added explicit docs fact drift table validator; no automatic semantic guessing. |
| QP-F5 | New archive/run manifest hygiene is useful, but legacy gaps should not block unrelated active work. | S2 | accepted-verified | Kept legacy warn semantics and documented current run / archive expectations. |
| QP-F6 | Closeout Run ID extraction treated placeholders, table headers, and Trace ID values as run IDs. | S1 | accepted-verified | Run ID extraction now validates concrete ID shape and excludes placeholders / Trace ID. |
| QP-F7 | Post-commit wording validator was wired into high closeout too broadly. | S1 | accepted-verified | Task closeout only runs post-commit wording when explicitly requested or Workflow Trace marks post_commit_closeout checked/required. |
| QP-F8 | Docs fact drift scan paths could read outside the repo or into runtime/archive/generated layers. | S1 | accepted-verified | Validator now enforces repo-local paths and denies `.agent-state`, `.agents/tasks`, Graphify/CodeGraph outputs, and evidence-free deferred rows. |
| QP-F9 | Workflow Trace ship-check wording matched `不可交付` as if it were a positive delivery decision. | S2 | accepted-verified | Positive ship-check decision detection now excludes negative Chinese/English delivery wording first. |
| QP-F10 | Concrete reviewer input packages can imply a reviewer ran while no Role Review Summary disposition exists. | S2 | accepted-verified | Behavior eval now covers this high-risk assessment boundary. |
| QP-F11 | Traceability matching used arbitrary shared words between matrix and ledger IDs. | S1 | accepted-verified | Matching now uses stable ID tokens containing letters and digits, not natural-language overlap. |
| QP-F12 | Closeout did not parse concrete `progress.md#Run Evidence` `run_id` cells. | S1 | accepted-verified | Concrete Run Evidence run IDs now trigger top-level run manifest validation. |
| QP-F13 | Post-commit wording detection misclassified positive completion text and returned overly detailed status data. | S1 | accepted-verified | Positive/negated closeout contexts are skipped, and output is reduced to counts plus line hashes. |
| QP-F14 | Workflow Trace / Run Evidence drift check missed template-standard columns. | S2 | accepted-verified | `tool / command` and `manifest / artifact` normalized columns now participate in evidence matching. |
| QP-F15 | Closeout run manifest extraction can over-read explanatory fixture text as current evidence. | S2 | accepted-verified | Closeout now validates structured Run ID fields and evidence-bearing tables, not arbitrary requirement prose. |
| QP-F16 | Closeout still treated planned `required_checks` and `Role Review Summary.unresolved_risk` text as evidence, while missing `Validation.evidence`. | S2 | accepted-verified | Evidence extraction is now allowlisted to evidence/artifact/manifest-bearing columns; `Validation.evidence` is covered by behavior eval. |
| QP-F17 | Docs fact drift did not reject dot-prefixed broad globs or common generated/runtime directories like `dist`. | S2 | accepted-verified | Path policy now normalizes `./` prefixes and denies common generated/runtime/cache/log directories. |
| QP-F18 | Post-commit closeout needed explicit upstream-sync coverage and redaction assertions for positive completion wording. | S2 | accepted-verified | Behavior eval now covers `--require-upstream-synced` pass/fail and ensures positive raw completion strings are not echoed. |
| QP-F19 | Local `/tmp` verification logs and untracked new scripts can make evidence look more durable than it is. | S3 | accepted | Progress now marks `/tmp` logs as not-persisted, and changed Python scripts are covered by py_compile plus whitespace scan. |
| QP-F20 | Blocking Matrix rows could be bypassed when ledger used suffixed IDs such as `QP-A4-stale` / `QP-A4-clean`. | S1 | accepted-verified | Strict traceability now fails blocking Matrix rows with no matching Final Evidence Ledger id. |
| QP-F21 | Ship Check delivery detection could treat ordinary `pass` before `not ready / blocked` as a positive delivery decision. | S2 | accepted-verified | Delivery decision parsing now prioritizes delivery-related lines and negative wording. |
| QP-F22 | Workflow Trace drift missed legacy Run Evidence columns such as `command / check` and `result`. | S3 | accepted-verified | Run Evidence matching now reads compatibility columns and `exit_code=0`. |
| QP-F23 | `post_commit_closeout=blocked` could pass closeout, while `not-needed` wording could fail standalone post-commit validation. | S2 | accepted-verified | Closeout now rejects blocked post-commit trace; standalone validator skips not-needed no-claim trace lines. |
| QP-F24 | Bare `dist` examples in docs drift could be interpreted as release artifact signals. | S2 | accepted-verified | Closeout no longer treats bare `dist` as a release artifact; archive/generated-dir examples stay non-release. |
| QP-F25 | `apply-starter-pack.sh` wrote CodeGraph local excludes for Git projects but missed Graphify output excludes, which could push projects toward tracked `.gitignore` workflow pollution. | S2 | accepted-verified | Added `/graphify-out/` and `**/graphify-out/` to local exclude management and cleaned the observed quant `.gitignore` drift. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| QP-D1 | Implement post-commit closeout as a separate validator. | The same task may run closeout before commit; post-commit checks need Git HEAD/upstream semantics and should not burden pre-commit work. |
| QP-D2 | Validate declared active Run ID only when present. | Existing projects may lack a Run ID; new templates do include it and should be checked. |
| QP-D3 | Keep docs fact drift table-driven. | A generic validator cannot infer business semantics safely; the task must name stale phrases and scan paths. |
| QP-D4 | Keep docs fact drift repo-local and summary-oriented. | Runtime evidence, history archives, and structural index outputs are not current docs/tests facts and should not be scanned by default. |
| QP-D5 | Treat post-commit closeout as an explicit phase, not normal implementation closeout. | High tasks often validate before commit; blocking them on post-commit wording would recreate workflow tax. |
| QP-D6 | Match traceability by stable IDs only. | Human descriptions like `login smoke` are not unique identifiers and should never cross-link unrelated acceptance rows. |
| QP-D7 | Redact post-commit validator detail. | Closeout needs enough evidence to act, not full Git status or status-section line text. |
| QP-D8 | Scope run-manifest closeout to evidence-bearing fields. | Negative examples and requirement prose can mention missing paths without claiming they are current run evidence. |
| QP-D9 | Keep task closeout evidence extraction allowlist-based. | Adding broad regexes would recreate false positives from plans, risks, examples, and table headers. |
| QP-D10 | Require exact/stable ledger ids for blocking Matrix rows. | Suffixed or split ledger rows must be reflected in the Matrix acceptance id, not inferred from prose. |
| QP-D11 | Treat ship-check delivery recommendation as distinct from test pass evidence. | Test suite pass is evidence, not a ship decision; negative delivery wording must win. |
| QP-D12 | Keep workflow generated-output ignores in local excludes for Git projects. | Business repositories should not need tracked `.gitignore` changes for workflow overlay / Graphify / CodeGraph generated data. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | updated | QP-F1-QP-F4 | high | validator routing changes | Canonical validator selection map. |
| `starter-pack/project/.agents/templates/progress.md` | promote | updates | updated | QP-F4/QP-F17 | high | evidence / closeout sections change | New tasks need optional docs drift check location and path boundary. |
| `starter-pack/project/.agents/scripts/validate-task-closeout.py` | promote | updates | updated | QP-F2/QP-F12/QP-F15/QP-F16/QP-F23/QP-F24 | high | closeout semantics change | Active run evidence and post-commit closeout gate. |
| `starter-pack/project/.agents/scripts/validate-doc-fact-drift.py` | promote | updates | updated | QP-F8/QP-F17 | high | docs drift scan boundary changes | Explicit stale docs phrase gate and generated/runtime denylist. |
| `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py` | promote | updates | updated | QP-F9/QP-F14/QP-F21/QP-F22 | high | workflow trace decision semantics change | Avoid false-positive ship-check drift and stale Run Evidence misses. |
| `starter-pack/project/.agents/scripts/validate-post-commit-closeout.py` | promote | updates | updated | QP-F13/QP-F18/QP-F23 | high | post-commit closeout semantics change | Avoid stale wording false positives, status leakage, unsynced upstream claims, and not-needed false positives. |
| `starter-pack/project/.agents/scripts/validate-traceability.py` | promote | updates | updated | QP-F20 | high | matrix/ledger linkage semantics change | Blocking Matrix rows require matching ledger ids. |
| `starter-pack/scripts/apply-starter-pack.sh` | promote | updates | updated | QP-F25 | high | workflow sync local exclude semantics change | Git projects should receive Graphify / CodeGraph generated-output excludes via `.git/info/exclude`. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| workflow miss | eval-candidate | behavior eval | quant closeout stale status | `run_behavior_evals.py` | post-commit validator should reject stale “未提交” text after HEAD/upstream sync |
| workflow miss | eval-candidate | behavior eval | quant active run manifest missing | `run_behavior_evals.py` | closeout should validate declared Run ID manifest |
| workflow miss | eval-candidate | behavior eval | quant matrix/ledger drift | `run_behavior_evals.py` | traceability should reject pending/planned matrix after PASS ledger |
| workflow miss | eval-candidate | behavior eval | quant stale future-work docs test | `run_behavior_evals.py` | explicit docs drift validator should catch configured stale phrase |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found placeholder Run ID false manifest checks | `run_behavior_evals.py` | closeout should ignore placeholders, table headers, and Trace ID values |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found docs path escape risk | `run_behavior_evals.py` | docs drift paths must stay repo-local and skip runtime/archive/generated layers |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found negative ship-check false positive | `run_behavior_evals.py` | `不可交付` must not count as a delivery pass |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found traceability natural-language ID overmatch | `run_behavior_evals.py` | stable acceptance matching must not use arbitrary shared words |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found Run Evidence table run_id not checked | `run_behavior_evals.py` | concrete Run Evidence run_id must require top-level manifest |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found post-commit positive wording false positive | `run_behavior_evals.py` | `已提交并推送` and `no uncommitted changes remain` must pass |
| validator false-positive | eval-candidate | behavior eval | source closeout treated explanatory fixture path as current run evidence | `run_behavior_evals.py` | non-evidence example paths must not trigger run manifest validation |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found planned `required_checks` / `unresolved_risk` paths treated as evidence | `run_behavior_evals.py` | only evidence-bearing columns should trigger run manifest validation |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found `Validation.evidence` missing from run manifest extraction | `run_behavior_evals.py` | Validation evidence must require top-level run manifest |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found docs drift generated dirs and `./**/*.md` accepted | `run_behavior_evals.py` | docs drift scan paths need explicit denylist and broad-glob normalization |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found blocking Matrix rows without matching ledger ids were skipped | `run_behavior_evals.py` | strict traceability must require matching Final Evidence Ledger ids |
| validator false-positive | eval-candidate | behavior eval | multi-agent review found English ship-check `not ready / blocked` could be misread as pass | `run_behavior_evals.py` | delivery decision parser must prioritize negative delivery wording |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found legacy Run Evidence result columns ignored | `run_behavior_evals.py` | compatibility Run Evidence columns should trigger stale trace checks |
| validator false-negative | eval-candidate | behavior eval | multi-agent review found `post_commit_closeout=blocked` did not block closeout | `run_behavior_evals.py` | blocked post-commit trace should fail final closeout |
| workflow-friction | eval-candidate | behavior eval | business sync audit found Graphify local exclude missing from Git-project sync path | `run_behavior_evals.py` | consider adding a fixture that protected `.gitignore` projects receive Graphify local excludes |

## Reboot Facts
- Current active task is `20260612-quant-pilot-closeout-hardening`.
- Scope was workflow source repo only; no business-project writes.
- Implementation used deterministic behavior fixtures before final validation.
