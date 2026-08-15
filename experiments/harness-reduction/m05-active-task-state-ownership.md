# M05 Active Task State Ownership Pass

> Status: local ownership pass complete; D1 experiment boundary ready for review
> Baseline: `789f3f0d`
> Scope: root `task_plan.md`, `findings.md`, `progress.md` and their installed/source consumers
> Authorization: analysis only; no Starter Pack, GHB, Codex Home, or business-project change
> R0 boundary: frozen; ordinary asset coupling does not create M27/M28
> External implementation reference: `docs/2026-08-15-deepseek-harness-integration-assessment.md`

## 1. Conclusion

M05 confirms that the current three-file design is not merely three Markdown templates. It is a shared carrier for cross-session memory, requirement/acceptance structure, routing, evidence, review, release, closeout, knowledge promotion, execution-loop governance, package hygiene, and Harness evolution. D1 therefore has large deletion leverage, but only if it preserves the small cross-session capability and refuses to preserve every borrowed workflow schema.

The local facts are:

- 128 Starter Pack files currently mention at least one root-state filename. They total 2,603,039 bytes: 35 scripts, 26 templates, 15 references, 45 eval assets, five README files, one `AGENTS.md`, and one workflow Skill. This is coupling/distribution/maintenance evidence, not per-task token evidence.
- The three core templates total 6,673 bytes. The three full templates total 90,804 bytes and expose 105 level-two sections. Thirteen state appendices add another 22,177 bytes.
- No installed Runtime script automatically creates or maintains the authoritative root three files. Main Codex writes them manually from templates. `create-task-archive.py` only copies completed state into an archive; behavior/smoke code writes fixture copies only.
- `current_task_snapshot.py` treats all three files as one consistency unit. It reads at most 36,000 bytes per file, requires a non-placeholder task id in every present source, and returns `partial` when one file is absent, truncated, or disagrees. A mostly narrative `findings.md` is therefore still mandatory for machine-level snapshot completeness.
- `progress.md` is the main governance database. Its full template has 54 level-two sections and is parsed by closeout, trace, evidence, review, release, knowledge, workflow-evolution, archive, and value-report code. Most of those responsibilities do not belong to M05 cross-session recovery.
- Base remains zero-hook. The full-profile planning hook reads a bounded in-memory view and emits a short message, so state bytes read are not equal to model-visible tokens. However, the hook then tells Main to read all three files; triggered complex-task context tax must be measured from actual reads, not inferred from file size.

The capability that M05 must preserve is much smaller:

```text
current task goal and boundary
+ approved/material decisions
+ current state and concrete next action
+ material tried/rejected paths
+ acceptance/verification summary
+ exact evidence pointers
```

Everything else must return to its owning mechanism and justify retention independently.

## 2. Quantitative boundary

### 2.1 Reference surface

| Family | Files mentioning root state | Interpretation |
|---|---:|---|
| Scripts, hooks, validators, installer/source scripts | 35 | Mixed semantic readers, name-only boundary checks, and assurance carriers |
| Templates and appendices | 26 | Current state shape plus optional mechanism schemas |
| Workflow/project references | 15 | Model-visible instructions when routed |
| Eval/behavior/full-profile eval assets | 45 | Mostly C02 assurance, not active-state product consumers |
| README files | 5 | Human/package documentation |
| Base `AGENTS.md` | 1 | Always-visible route and state authority |
| `planning-with-files` Skill | 1 | Triggered manual maintenance wrapper |
| Total | 128 | Coupling inventory; not 128 required Runtime dependencies |

The 2.60MB referenced-file total must not be presented as a D1 token saving. Many assets are never loaded in a business task, and the full Hook only exposes a bounded summary. D1 records actual `workflow_context_reads`, returned chars/tokens, and state writes.

### 2.2 State template surface

| Carrier | Bytes | Level-two sections | Current role |
|---|---:|---:|---|
| `task_plan.core.md` | 2,130 | 10 | Goal/route/requirement/scope/verification/execution skeleton |
| `findings.core.md` | 1,452 | 6 | Facts, failed attempts, decisions, reboot facts |
| `progress.core.md` | 3,091 | 8 | Current status, trace, files, validation, acceptance, handoff |
| Core total | 6,673 | 24 | Minimum current V5 three-file representation |
| `task_plan.md` full | 28,426 | 38 | Plan plus behavior/design/tool/index/review/release schemas |
| `findings.md` full | 12,346 | 13 | Findings plus defect/knowledge/feedback schemas |
| `progress.md` full | 50,032 | 54 | Lifecycle/governance/evidence/review/release/evolution hub |
| Full total | 90,804 | 105 | Maintenance surface; not default model context by itself |
| 13 state appendices | 22,177 | triggered snippets | Optional mechanism schemas copied into root state |

## 3. State producer and carrier ownership

| Asset | Producer | Strongest consumer evidence | Actual M05 value | Candidate action |
|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | Harness maintainer | lines 6–16 route fast/complex and make three files the active complex-task state; line 56 routes to the Skill | Select when persistent handoff is needed | `REWRITE`: retain a short persistence trigger, not three-file/Gate lifecycle |
| `.agents/skills/planning-with-files/SKILL.md` | Harness maintainer | procedure requires manual synchronization and sends G06/G21 semantics elsewhere | Thin manual handoff guidance | `ABLATE-WITH-M21`; D1 must not depend on wrapper-chain value |
| `task_plan.core.md` | copied/edited by Main | Main, snapshot routing, tooling router, traceability/closeout | Goal/scope/acceptance plus some current-task boundary | `REPLACE-WITH-SHORT-TASK` |
| `findings.core.md` | copied/edited by Main | Main; snapshot task-id completeness; knowledge/closeout paths | Key decisions and material failed paths | `FOLD-SELECTIVELY-INTO-TASK`; narrative history does not survive by default |
| `progress.core.md` | copied/edited by Main | Main, snapshot, planning Hook, closeout family | Current/next/handoff and bounded verification conclusion | `FOLD-SELECTIVELY-INTO-TASK` |
| Full `task_plan.md` template | copied/edited by Main when expanded | many M03/M04/M06–M12/M18/M20 consumers | Only a minority is cross-session memory | `RETIRE-AS-DEFAULT`; surviving sections return to owners |
| Full `findings.md` template | copied/edited by Main when expanded | M15/M16/M20/C01 plus Main | Decisions/known-bad may be useful; promotion machinery is separate | `RETIRE-AS-DEFAULT`; preserve only task-local tried/rejected facts |
| Full `progress.md` template | copied/edited by Main when expanded | M08–M14/M16/M18/M20/M26/C01/C02 | Current/next/handoff only | `RETIRE-AS-DEFAULT`; largest borrowed-governance hub |

### 3.1 Appendix ownership

| Appendix asset | Current root destination | Primary owner(s) | M05 disposition |
|---|---|---|---|
| `task_plan.behavior-appendix.md` | `task_plan.md` | M07 | Not M05; evaluate with Behavior Contract |
| `task_plan.defect-appendix.md` | `task_plan.md` | M07/M16 | Not M05; keep only durable/task-recovery facts that prove value |
| `task_plan.risk-release-appendix.md` | `task_plan.md` | M11/M12/M18 | Optional capability data, not core state |
| `findings.defect-appendix.md` | `findings.md` | M07/M16 | Not M05; task-local failed-path fact may be folded into `Tried / Rejected` |
| `findings.feedback-skill-appendix.md` | `findings.md` | C01/M20/M21 | Source/governance candidate, not active handoff |
| `findings.knowledge-environment-appendix.md` | `findings.md` | M16 | Durable knowledge must leave transient task state |
| `progress.bounded-next-step-appendix.md` | `progress.md` | M26 | Retirement candidate; a concrete `Next` does not require loop state |
| `progress.evidence-waiver-appendix.md` | `progress.md` | M09 | Claim integrity may survive; ledger/waiver schema does not inherit M05 retention |
| `progress.human-decision-appendix.md` | `progress.md` | M02/M06/C01 | Product decision result may be a task decision; generic surface machinery is separate |
| `progress.release-appendix.md` | `progress.md` | M12 | Release-only optional capability |
| `progress.reviewer-appendix.md` | `progress.md` | M11 | Reviewer optional capability; no second task state |
| `progress.structural-index-appendix.md` | `progress.md` | M18 | Explicit optional capability |
| `progress.trace-to-eval-appendix.md` | `progress.md` | C01/C02 | Harness-source learning, not business handoff |
| `workflow-source-change-attribution.md` | `progress.md` | C01/M14 | Harness-source experiment/closeout, not M05 |

## 4. Active Runtime consumers

The edge below explains what breaks today if the filenames disappear. It does not grant retention.

| Asset | Reads or assumes | Strongest current edge | Product responsibility | D1 disposition |
|---|---|---|---|---|
| `current_task_snapshot.py` | all three; id, lifecycle, risk, impact, next | imported by `context-select`, migration, closeout, and full planning Hook | bounded state detection/recovery | `REWRITE-OR-REMOVE`: one bounded `TASK.md` reader only if a consumer still needs it |
| `context-select.py` | snapshot; conditionally requires all three | complex-like route lines 250–304 | report-only context selection | `REWRITE-TO-TASK`; absence must not force three-file completeness |
| full `planning-hook.py` | all three through snapshot; Task/phase/checklist/next/handoff | SessionStart/UserPrompt/PostBash/Stop via full Hook | optional recovery reminder and stop hint | `REWRITE-TO-TASK-IF-M17-SURVIVES`; Base D1 is not charged this optional path |
| full `planning-session-catchup.py` | session events that updated any of three filenames | explicit opt-in only | detect unsynced session history after state write | `ABLATE-WITH-M17/M21`; do not preserve three names for catchup |
| full `hook-dispatch.sh` | root-state file presence | full/assist Hook dispatcher | invokes bounded planning Hook | `REWRITE/ABLATE-WITH-M17` |
| `tooling-router.py` | `task_plan.md` Risk Tier, Verification Matrix, IDs | explicit tool routing | M08/M20 deterministic tool selection | Not M05; either consume a surviving verification input or retire with owners |
| `skill-curator-report.py` | findings skill candidates; progress intake/assessment | explicit report | C01/M20/M21 skill governance | Not M05 |
| `workflow-value-report.py` | progress workflow/review/release/evolution tables; findings feedback | explicit report | C01 mechanism evaluation | Not M05; source/experiment input should not force business state |
| source `workflow-sync-audit.py` | all three only to find run references | explicit source/installer audit | package/run hygiene | `REWRITE`: scan the one carrier plus exact artifact refs |
| `create-task-archive.py` | all three; copies them and derives summary | explicit closeout/archive | M15 historical record | `REWRITE-WITH-M15` only if archive benefit survives |
| `classify-worktree-dirty.py` | names only | dirty classification | M13 delivery boundary | Replace three names with current local state carrier; no semantic parser needed |
| `validate-workflow-overlay-boundary.py` | names only plus required template/script package | Base delivery route | M13/M23/M25 | Rewrite the narrow local-overlay list; state representation is incidental |
| `apply-starter-pack.sh` | names only in local Git excludes | installer | M23/M24 | Replace excludes on actual product migration; installer does not create state |
| `sensitive-command-guard.py` | no read; message tells Main to write progress | full Hook safety hint | M01/M13 | Remove progress-specific wording; no M05 dependency |

## 5. Parser and validator consumers

### 5.1 Direct semantic consumers

| Asset | State sections consumed | Primary owner(s) | D1 treatment |
|---|---|---|---|
| `validate-active-task-migration.py` | all-three task id, task-plan risk, progress implementation signals | M25 + M05 | `RETIRE-WITH-M25`; do not add TASK compatibility lifecycle to normal tasks |
| `validate-doc-fact-drift.py` | progress `Docs Fact Drift Check` | M14/M16 | Not M05 |
| `validate-evidence-waivers.py` | plan risk/scope; progress ledger/waiver/debt | M09 | Preserve “evidence before PASS,” not these tables |
| `validate-execution-loop-health.py` | plan risk; progress failure/loop tables | M26 | Not M05; `Tried / Rejected` is a lighter environment affordance |
| `validate-knowledge-promotion.py` | plan architecture; findings feedback/knowledge; progress trace/intake | M16/C01 | Durable knowledge must not force transient three-file state |
| `validate-post-commit-closeout.py` | all three; current status/next/trace/validation/handoff/reboot | M14 | `RETIRE-CANDIDATE`; not a D1 recovery oracle |
| `validate-release-artifact-source.py` | plan risk/scope; progress release/waiver | M12 | Optional release extension |
| `validate-review-authorization.py` | all three; review boundary and implementation evidence | M01/M10 | Keep authority invariant in narrower form; no three-file requirement |
| `validate-reviewer-assessment.py` | plan route/risk; progress reviewer/release/waiver tables | M11 | Optional reviewer package |
| `validate-task-closeout.py` | all three and many mechanism-specific sections | M14 aggregator | Do not rewrite before upstream retirement; not an outcome oracle for D1 |
| `validate-traceability.py` | plan behavior/examples/matrix/map; progress ledger/waiver/reconciliation | M06–M09 | Representation-coupled; use business/hidden oracle in D1 |
| `validate-workflow-evolution.py` | progress workflow-evolution decision | C01 | Source experiment only |
| `validate-workflow-trace-consistency.py` | plan risk/scope; progress trace/review/release/index/evidence | M14/M18 plus optional owners | Retire with Workflow Trace; not M05 |

### 5.2 Indirect/name-contract consumers

| Asset | Current assumption | Why it is not M05 retention evidence |
|---|---|---|
| `validate-dynamic-agent-campaign.py` | campaign manifest lists all three as authoritative and points to progress review summary | It validates M11 orchestration metadata, not cross-session recovery |
| `validate-role-review-packet.py` and packet templates | task plan is a source snapshot; reviewer may read three files | Reviewer input can consume Agreement/technical brief without owning active state |
| `validate-task-archive-hygiene.py` | archived directory contains three historical copies | M15 archive shape is independently ablatable |
| `campaign-manifest.json`, `multi-agent-campaign.md`, role-review templates | hard-code three-file authority/pointers | Optional M11 artifacts must be rewritten or retired with M11 |

`validate-task-closeout.py` remains a real execution fan-in, but that only proves current breakage. Its child validators belong to M01/M06–M16/M19/M20/M26/C01. D1 must not preserve all of them by calling their tables “task state.”

## 6. Information ownership: what survives one short carrier

| Current information | Current representations | Actual owner | Short-carrier decision |
|---|---|---|---|
| Active task identity | all three files; Current Status; Reboot Facts | M05 | One title/id at most; do not require three-way equality |
| Goal and product boundary | Task/Goal/Context/Requirement/Scope/Handoff | M02/M05/M06 | One bounded Agreement/Goal + Scope/Non-goals block |
| Current phase/state | task-plan phase; progress Current Status; findings Reboot Facts; Workflow Trace | M05/M14 | One `Current`; lifecycle enums and trace rows do not survive M05 by default |
| Next action | progress Current Status, Next, Handoff; findings Reboot Facts | M05 | One concrete `Next` in first D1 experiment |
| Approved/material decisions | task assumptions/design; findings Decisions; progress human surface | M02/M05/M06 | One `Decisions & Facts` block; product approval result is not duplicated |
| Failed paths | task Failed Attempts; findings Errors; progress loop/guard/handoff | M05/M26 | One optional `Tried / Rejected` list, only for paths likely to recur |
| Acceptance | Requirement Contract, Verification Matrix, Acceptance criteria, progress Acceptance Evidence/Ledger/Reconciliation | M06/M08/M09 | One observable Acceptance summary; exact results remain evidence pointers |
| Raw command/test evidence | progress Validation, Run Evidence, Ledger, manifests | M08/M09 | Git/test/artifact remains source; carrier stores bounded conclusion + exact path/ref |
| Changed files/diff | progress manifest, dirty summary, Diff-to-Plan, Git | M13/M14 | Git is authoritative; do not manually reproduce a file database in M05 |
| Reviewer state | progress reviewer tables, packets, campaign manifests | M11 | Optional technical assurance artifact; never second task state |
| Release provenance | progress release table and `.agent-state` packet | M12 | Optional release evidence, referenced only when triggered |
| Durable knowledge | findings promotion/known-bad/environment debt | M16 | Promote stable conclusion outside transient TASK; do not keep promotion lifecycle in M05 |
| Workflow/eval feedback | findings/progress feedback and trace-to-eval | C01 | Harness-source experiment artifact, not business task state |

The first D1 candidate therefore remains:

```text
Goal / Requirement Agreement reference
Scope / Non-goals
Approved Decisions & task-relevant facts
Current
Next
Tried / Rejected (only when material)
Acceptance / Verification summary
References (exact pointers, not copied evidence)
```

This is an information contract for the experiment, not a frozen Markdown schema.

## 7. Assurance coupling

Forty of the 58 Base Markdown eval cases mention one or more root-state filenames. The current split is 26 cases mentioning `task_plan.md`, 16 mentioning `findings.md`, and 34 mentioning `progress.md`. The union is 40 because many cases repeat the same carrier assumptions.

Additional assurance consumers are:

| Asset/family | Current edge | D1 disposition |
|---|---|---|
| `test_current_task_snapshot.py` | executes complete/partial/missing/truncation/id-conflict parser cases | Replace with a narrow candidate-carrier recovery test only after D1 wins |
| `run_behavior_evals.py` | creates many three-file fixtures and invokes state validators | Do not mechanically port every table fixture; keep surviving product behavior |
| `run_harness_modularization_evals.py` | asserts snapshot, context selection, overlay, archive, and state package contracts | Rewrite with surviving M05/M13/M15 contracts |
| `run-workflow-evals.sh` | fixture/runner fan-in plus Markdown case presence | C02 already marks prose presence as non-retention evidence |
| Base/full/fast smoke | requires templates/parser/eval assets and builds state fixtures | Shrink after semantic decisions; do not make old smoke the D1 outcome oracle |
| source self-check/package contract | exercises installed old contracts | Used for final product migration, not for paired D1 quality scoring |

The C02 per-case ownership map remains authoritative for which prose/eval rows retire with each Mxx. M05 does not reopen that taxonomy.

## 8. D1 experiment correction

### 8.1 Frozen A0 is a workload oracle, not a ready-made state arm

The frozen A0 manifest uses `experiments/workflow-cost/fixtures/*/base/TASK.md` as an immutable business requirement/contract for A0-04, A0-07, A0-11, and A0-13. Those files also contain legacy packet/delegation instructions and the A0 `must_not_happen` rules prohibit editing them.

Therefore:

```text
fixture TASK.md
!=
D1 mutable active-task handoff carrier
```

`A0-11` deliberately says the handoff oracle does not require a three-file or TASK representation. That makes it useful for outcome comparison, but it does not exercise the current three-file parser/hook/validator machinery.

Do not edit the frozen A0 manifest or silently reinterpret its fixture `TASK.md`. D1 needs experiment-specific state overlays derived from the same code fixture and product request.

### 8.2 Paired D1 arms

Use the same base commit, business request, model/reasoning, tool surface, repo contents, and outcome oracle:

```text
Arm A
current three core files
+ current bounded state instructions

Arm B
one short mutable active-task carrier
+ minimal equivalent state instructions
```

Arm B is not a smaller workflow database. Its additional information constraints are:

```text
one active fact per model invocation -> one representation
raw evidence -> Git / test / file / artifact
carrier -> bounded conclusion + exact locator + retrieval hint
```

The carrier must not duplicate the Requirement Agreement, full test output, prior-chat summary, and historical diff as parallel active representations. Deterministic duplicate/output removal precedes any semantic summary. These are Arm B representation rules, not a new compaction Runtime or a third experimental arm.

For recovery trials, Turn 2 receives only:

```text
the user's continuation
+ the active carrier for that arm
+ the repository
```

It does not receive prior chat or the ownership document.

Legacy representation validators are not valid D1 outcome judges: they would award Arm A for retaining their own schema. The primary order is business/hidden tests, exact scope oracle, recovery rubric, repeated-failed-path observation, and completion-claim evidence. Source/package smoke becomes relevant only after a candidate is selected for product integration.

### 8.3 Recovery coverage decision

One A0 recovery sample is insufficient to generalize H3. Without changing the frozen A0 set, D1 should add a small experiment-only supplement covering:

1. standard diagnosis handoff before the first edit;
2. a failed path that must not be retried after resume;
3. a large verification result represented by conclusion plus exact artifact pointer;
4. an already-approved product decision that must not be reopened as a technical question.

These are D1 fixtures/variants, not new Mxx mechanisms and not default CI.

For item 3, the outcome oracle must test more than locator presence: the resumed Main must resolve the pointer, retrieve the necessary bounded evidence, and reach a conclusion consistent with the authoritative result. A head/tail preview without a searchable full artifact fails this case.

## 9. D1 readiness and product-integration boundary

M05 ownership is sufficient to start the paired D1 experiment. It is not sufficient to switch the production Starter Pack directly.

### Ready now

- freeze the D1 state information contract;
- create experiment-only A/B carrier overlays;
- run A0 quality subsets plus D1 recovery supplements;
- measure H1–H4 and the eight existing context-quality proxies;
- use no new Gate, Runtime state, validator engine, or compatibility database.

### Not authorized yet

- delete the three root files from Base;
- rewrite `AGENTS.md`, hooks, validators, templates, or installer;
- preserve legacy three-file tables through a persistent generated projection;
- claim D1 quality/cost benefit from template byte counts alone;
- make P1 or Reviewer part of the default path.

If Arm B passes H3/H4 and materially improves H1/H2, product integration should proceed in dependency order:

1. make the selected short carrier the only active model-visible task state;
2. rewrite or remove `current_task_snapshot` and `context-select` dependencies;
3. adapt optional full Hook only if M17 independently survives;
4. move archive behavior to M15 and durable knowledge to M16;
5. replace delivery/exclude filename lists mechanically;
6. retire or rewrite validators/evals/smoke with their owning Mxx during R3–R5;
7. do not maintain root three files and TASK as dual authoritative state.

## 10. Ownership disposition

| Question | Result |
|---|---|
| Is three-file growth only an archival-discipline problem? | No. `progress.md` is a multi-mechanism governance carrier, and machine completeness requires all three sources. |
| Does D1 require a JSON/Kernel first? | No. There is no automatic transactional writer to replace; a smaller manual carrier can be tested directly. |
| Can every current parser/validator be called an M05 consumer? | No. Most consume schemas owned by other Mxx mechanisms. |
| Can old validators judge D1? | No. They are coupled to the incumbent representation. |
| Can frozen A0 directly serve as the D1 three-file/TASK pair? | No. Its `TASK.md` is immutable business input, and A0-11 is representation-neutral. |
| Is D1 ready to experiment? | Yes. |
| Is the Starter Pack ready for production migration? | No; only after paired evidence and later R3–R5 dependency retirement. |

## 11. Verification notes

This ownership pass used repository-local evidence because consumer ownership is a local source fact. External context-engineering sources recorded in the R0/C02 documents and the DeepSeek Harness integration assessment inform the one-active-representation and bounded-reference hypotheses, but cannot establish which local asset executes or parses the three files or prove D1 benefit.

The inventory was generated with hidden-path-aware searches and direct source inspection. Important checks include:

```text
rg --hidden over all three root filenames and CLI flags
source inspection of snapshot/context/hook/archive/closeout paths
template byte and heading counts
Markdown eval union/count by root filename
write-path search separating Runtime writers from fixture/archive writers
```

No Starter Pack smoke is required for this pass because no Starter Pack file changed.

## 12. Handoff

The next artifact should be a small D1 state-ablation experiment contract, not another architecture memo. It should define the two carrier overlays, the four recovery supplements, measurement capture, and pass/fail rules while leaving the frozen A0 manifest unchanged.

> M05 first pass result: the three files are a shared implementation carrier for many mechanisms, not one indivisible product contract. Preserve bounded cross-session recovery; let every trace, ledger, review, release, knowledge, loop, and closeout schema return to its own owner. D1 may now begin as a paired experiment, but production migration waits for evidence.
