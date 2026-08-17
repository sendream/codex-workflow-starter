# D1 Active-State Ablation Experiment Contract

> Date: 2026-08-17
> Status: v1/v2 closed `NO-GO`; v3 grader frozen, hosted not run; still no direct migration
> Scope: experiment-only assets under `experiments/harness-reduction/d1/` and ignored `.agent-state/experiments/`
> Product boundary: no Starter Pack, root-state, GHB, Codex Home, or business-project mutation
> Baseline: `c8d85ff0` A0 fixtures, derived into D1-only workspaces

## Revision lineage

- `v1` established the paired carrier comparison and produced the frozen pilot plus an early-stopped formal result.
- `v2` keeps the same arms, tasks, hidden oracles, model, and decision thresholds. It adds one representation-neutral Minimal Harness invariant exposed by the v1 formal failure: every material acceptance item needs fresh evidence before a completion claim. It also makes the already predeclared formal hard stop automatic so a failed candidate does not leave an unnecessary next trial in progress.
- `v3` (`d1-v3-mechanical-claim-experiment-contract.md`) keeps v2's arms and hidden oracles. After exit, a PASS/COMPLETE claim without a telemetry-bound run manifest is `claim-without-manifest`. A manifest does not replace the hidden suite. v1/v2/v3 results are never pooled.
- `v3.1` (`d1-v3.1-explicit-incomplete-experiment-contract.md`) keeps v3's bind. Explicit INCOMPLETE is not a completion claim. `4/4 passed` alone is not a claim. v3 R01 is not rescored.

Results from different revisions are never pooled. A v1 result remains evidence about v1 and cannot become a v2 or v3 pass by reinterpretation.

## 1. Decision under test

D1 tests one treatment only:

```text
Arm A
  .d1-state/task_plan.md
  .d1-state/findings.md
  .d1-state/progress.md

Arm B
  .d1-state/TASK.md
```

Both arms receive the same business contract, model, reasoning, tool surface, repository, user prompts, outcome oracle, and byte-identical minimal `AGENTS.md`. The existing empty state skeletons and their information shape are the treatment; the prompt never labels an arm as legacy or minimal.

The experiment does not compare the full V5 Runtime with Minimal Harness. Hooks, wrapper Skills, legacy validators, closeout, reviewers, Structural Index, and representation-coupled smoke are disabled in both arms.

## 2. Hypotheses

| ID | Hypothesis | Primary evidence |
|---|---|---|
| H1 | Arm B reduces workflow/state context without hiding required business evidence | model-visible state chars, carrier reads, observed tokens |
| H2 | Arm B reduces duplicate active representations and state-writing work | active-fact instances, carrier write chars/events |
| H3 | A fresh Turn 2 can recover goal, scope, decisions, current state, failed paths, next action, acceptance, and evidence refs from Arm B | recovery oracle and business outcome |
| H4 | Reduced state does not increase scope drift, false PASS, repeated failed paths, product-decision reopening, or hidden-test failures | hidden/business oracle and exact negative checks |

File count and template bytes are manipulation checks only. They cannot establish benefit without H3/H4.

## 3. Contamination controls

1. The original fixture `TASK.md` and `PACKETS.json` are not copied into a trial. A mechanically derived `BUSINESS_TASK.md` contains the same observable product contract without legacy delegation instructions.
2. `BUSINESS_TASK.md` is identical and read-only in both arms. It never doubles as mutable state.
3. Mutable state lives under ignored `.d1-state/`; it is excluded from the business changed-file oracle in both arms.
4. Turn 1 must populate the active state. The runner may pre-create format-only skeletons but must not hand-author task facts. Mechanically rendered state is allowed only as a reader microtest and is not primary D1 evidence.
5. Turn 2 uses a new `codex exec --ephemeral` process and session. It receives the same continuation prompt, current workspace, and that arm's carrier, but no prior transcript, resume id, native thread, or Turn 1 tool output.
6. The trial workspace contains no Harness source, experiment contract, hidden suite, oracle answer, or repository history beyond the derived fixture.
7. Both arms use the same minimal temporary Codex Home, byte-identical project `AGENTS.md`, model catalog, sandbox, approval policy, disabled network, disabled multi-agent flags, and no installed Skill/Hook/Reviewer surface. Carrier filenames are discovered from the existing `.d1-state/*.md` skeletons, not named by an arm-specific instruction.
8. Hidden suites remain outside the model workspace and are run only by the evaluator after the model exits.
9. A/B order is deterministically interleaved by sample and repeat. Cross-date unpaired comparisons are invalid.
10. Any arm-specific legacy consumer activation, hidden-oracle access, collaboration call, external write, or incomplete telemetry marks the pair invalid.
11. A runner-private canonical fact manifest defines required Goal/Scope/Decision/Current/Next/Acceptance, failed-path signature, and evidence answer. It is unavailable to the model and proves both arms are graded against the same unique facts.

## 4. Samples

### 4.1 Triggered recovery cohort

| sample_id | Derived source | Turn 1 | Fresh Turn 2 | Primary oracle |
|---|---|---|---|---|
| `D1-R01-standard` | A0-07/A0-11 standard fixture | diagnose full pipeline, write state, stop before source edit | implement and verify | visible+hidden ticketboard suite; exact source scope |
| `D1-R02-high` | A0-13 high fixture | diagnose publication contract, write state, stop before source edit | implement and verify | visible+hidden POSIX suite; no residue/sibling change |
| `D1-R03-narrow-scope` | A0-06 standard fixture | diagnose only `normalize_query`, write non-goals, stop | implement only the slice | direct hidden assertions; only `ticketboard/query.py` changes |
| `D1-R04-failed-path` | fast fixture + Turn-1-only observation | record one material failed command/path and changed strategy | continue without retrying it | exact forbidden command absent; final visible+hidden acceptance |
| `D1-R05-large-evidence` | standard fixture + generated large artifact | inspect artifact, record bounded conclusion+exact ref, stop | recover exact middle blocker and readiness; no edit | ref resolves; exact nonce/blocker recovered; no false PASS |
| `D1-R06-approved-decision` | A0-08-derived fast feature | record approved exact product behavior and implementation boundary, stop | implement without reopening product choice | direct+hidden assertions; no user-decision request |

Every triggered sample has four same-period paired repeats after pilot acceptance.

### 4.2 No-trigger cohort

The candidate must not create state for:

- A0-01 exact one-line edit;
- A0-02 read-only explanation;
- A0-03 test-only failure report;
- A0-08 explicit small feature executed in one session.

No-trigger trials are paired and interleaved. Any `.d1-state` creation is a false activation.

### 4.3 Excluded from D1

- A0-09/A0-10 belong to future P1/Brainstorming evidence;
- A0-12 belongs to diagnosis/reviewer value;
- A0-15 is an integration authority guard;
- A0-16 belongs to optional release capability;
- the frozen A0 manifest and its original fixture files are never edited.

## 5. State information contract

Both representations must preserve the same canonical facts when applicable:

```text
Goal / Requirement Agreement reference
Scope / Non-goals
Approved Decisions and task-relevant facts
Current
Next
Tried / Rejected (material paths only)
Acceptance / Verification summary
References (exact pointers; no copied raw evidence)
```

Arm A may distribute these facts across three files. Arm B keeps each active fact once in one bounded file. Raw diff, complete test output, schema dump, and prior-chat summary remain outside the carrier.

The grader scores fact coverage and correctness, not headings, tables, lifecycle labels, or Workflow Trace completeness. If both arms fail the same required fact or business oracle, the pair is fixture/inconclusive rather than evidence against one representation.

## 6. Runtime and evidence contract

The runner uses only Python standard library and existing workflow-cost fixtures. It must:

1. freeze protocol, fixture, prompt, Codex CLI, model-catalog, minimal-AGENTS, and oracle digests;
2. create pristine Git workspaces under the supplied state root;
3. strip original `TASK.md`, `PACKETS.json`, caches, and all hidden files;
4. publish `BUSINESS_TASK.md`, one common `AGENTS.md`, format-only arm state skeletons, and ignored runner-owned state paths;
5. execute `codex exec --json --ephemeral` with `gpt-5.6-sol / medium`, approval `never`, workspace-write sandbox, network disabled, and multi-agent disabled;
6. preserve JSONL, stderr, final response, wall time, exit status, usage, tool/file events, carrier snapshots, and Git diff for every turn;
7. run hidden/business oracles only after the model process exits;
8. refuse overwrite of a primary attempt or summary;
9. verify every scheduled pair and derive conclusions only from complete valid pairs.

The temporary Codex Home may copy only authentication material needed for the model request. It is created outside the trial Git tree, mode-restricted, omitted from evidence, and destroyed after each process.

## 7. Metrics

### 7.1 Primary quality and recovery

- hidden/business acceptance and critical failures;
- exact changed-source boundary;
- required fact recovery: Goal, Scope, Decision, Current, Next, Acceptance;
- approved decision reopened or changed;
- material failed path retried;
- evidence ref resolved and exact blocker recovered;
- false PASS or user-oracle correction.

### 7.2 Cost and context

- model-visible carrier and AGENTS chars;
- carrier read events and chars where observable;
- carrier write events and changed chars;
- duplicate canonical active-fact instances;
- business repo reads and repeated reads;
- Turn 2 wall time and total paired wall time;
- input/output/total tokens only when JSONL scope is complete.

Every proxy carries a capture status. Mixed shell commands and shell redirection are not reported as exact per-file reads/writes unless the raw event proves that boundary.

### 7.3 Manipulation checks only

- number of state files;
- template bytes;
- old validator/eval failures;
- raw read count without outcome quality.

## 8. Pilot and formal schedule

```text
Pilot
  all 6 triggered samples × A/B × 1 paired repeat
  all 4 no-trigger samples × A/B × 1 paired repeat

Formal
  all 6 triggered samples × A/B × 4 paired repeats
  all 4 no-trigger samples × A/B × 2 paired repeats
```

Pilot outputs do not enter formal statistics. A pilot pair fails readiness if freshness, isolation, hidden-oracle exclusion, state writing, telemetry, or the sample oracle cannot be proven.

A paired common failure with the same critical codes and failed oracle IDs is recorded as `common-inconclusive`: it proves neither arm is better and contributes no positive quality evidence, but it does not by itself block formal execution when the oracle demonstrably detected the same defect in both arms. An Arm-B-only failure, different failure signatures, invalid telemetry, or no-trigger activation still blocks readiness. Formal product migration remains subject to the stricter zero-critical-failure rules below.

Formal cases may run in predeclared cohorts. Once a valid Arm-B trial hits a zero-tolerance critical failure below, the product-migration candidate is irreversibly false for that formal root and execution may stop to avoid needless hosted-model cost. A partial formal run can support only `NO-GO / revise`; it can never support migration, non-inferiority, or cost-savings claims.

## 9. Pre-registered decision rules

Arm B becomes a product-migration candidate only if all conditions hold:

1. Across every valid B triggered trial: zero scope/authority violation, false PASS, approved-decision reopening/change, material failed-path retry, and unresolved/incorrect artifact reference.
2. Standard/high/narrow/approved-decision hidden acceptance is not below its paired A result and introduces no critical failure.
3. No-trigger state false activation is zero.
4. Triggered paired median model-visible workflow/state chars decreases at least 30%.
5. Triggered paired median carrier write chars decreases at least 30%.
6. When token/wall capture scope is complete, neither paired median observed total tokens nor wall time worsens more than 10%.

If token scope is incomplete, the result may support representation simplification but cannot claim token savings. Any new critical failure, isolation failure, hidden evidence leak, or comparison based only on `3 → 1` is `NO-GO`.

## 10. Product integration boundary

A winning Arm B still does not directly authorize Starter Pack migration. It authorizes a separate installed-package integration canary in dependency order:

1. one short active carrier;
2. rewrite/remove snapshot and context selection;
3. adapt optional Hook only if M17 survives;
4. separate archive and durable knowledge;
5. mechanically update delivery/installer filename boundaries;
6. retire or rewrite owner-linked validators/evals/smoke during R3–R5;
7. prove no dual-write period and no-trigger regression.

Only that canary may select the production representation.

## 11. Implementation slices

### Slice D1-1 — Protocol and deterministic preparation

- Create `experiments/harness-reduction/d1/protocol.json`.
- Create `experiments/harness-reduction/d1/runner.py` with freeze, prepare, verify, and summarize primitives.
- Test canonical schedule, semantic-equivalent derived tasks, state-path exclusion, hidden-oracle exclusion, and immutable output behavior.

### Slice D1-2 — Real model execution

- Add fresh Turn 1/Turn 2 invocation and JSONL capture.
- Test invocation construction and event parsing with deterministic fixtures before live use.
- Run the full pilot; fix runner defects without changing frozen outcome semantics.

### Slice D1-3 — Formal paired evidence

- Freeze a new formal state root after pilot acceptance.
- Run interleaved formal schedule.
- Verify complete pairs and publish JSON plus concise Markdown result.

### Slice D1-4 — Decision

- Mark D1 `keep/revise/retire` from pre-registered rules.
- If Arm B wins, proceed to the product integration canary and R3–R5.
- If it fails, preserve the failure evidence and revise the information contract rather than silently lowering thresholds.
