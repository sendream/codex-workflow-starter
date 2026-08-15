# C02 Assurance Ownership Pass

> Status: C02 first pass closed; demolition map, not a retention decision  
> Baseline: `8d7385e7`  
> Scope: installed validators, eval runners/cases/fixtures, Base/full smoke, and their source/package consumers  
> Authorization: analysis only; no Starter Pack, GHB, Codex Home, or business-project change  
> R0 boundary: frozen; ordinary asset coupling does not create M27/M28

## 1. Conclusion

The expert's three constraints are correct and are adopted as C02 working rules:

```text
consumer != retention justification
oracle self-reference != product dependency
HOLD != KEEP
```

Local inspection adds one stronger finding: the current assurance surface contains both real execution dependencies and large self-preserving oracle loops. They must not be treated alike.

- The installed C02 inventory measured here contains 29 validators/verifiers, 4 runners, and 58 Markdown eval cases: 91 assets and 1,976,558 bytes, about 61.5% of the installed `.agents/` tree. This is distribution and maintenance-tax evidence, not per-task token evidence.
- The former 211,312-byte `verify-workflow-smoke.sh` contained 162,238 bytes (76.8%) in `run_legacy_secondary_behavior_smoke()`, which had no call site. A separately verified R5 cleanup removed that body while preserving the active package-contract output and Base/full self-checks.
- All 58 Markdown eval cases are required and shape-checked by `run-workflow-evals.sh`, but the files are not executed as behavioral scenarios. Their strongest common consumer is an existence/format oracle. Many are also asserted by smoke, creating a self-referential assurance loop.
- Some dependencies are real: `validate-task-closeout.py` conditionally executes 16 child validators; Base `AGENTS.md` routes delivery cleanup to `validate-workflow-overlay-boundary.py`; full-profile and CI paths execute the fast and hooks smoke checks. These edges explain current breakage if an asset is removed, but still do not prove the protected mechanism deserves retention.

C02 therefore authorizes no deletion. It identifies where later R3/R5 mechanism retirement will collapse code naturally, and where a smaller product contract must replace a current implementation. External review of commit `a7dc92ee` confirmed the two central source findings; R0 remains frozen and C02 taxonomy is closed unless the existing reopening rule is met.

### 1.1 Post-review disposition

| Review proposal | Main Codex disposition | Reason |
|---|---|---|
| Close C02 first pass without reopening R0 | ACCEPT | The ownership graph now separates active execution, package/routing contracts, oracles, and self-reference sufficiently for later deletion work |
| R1-A may conclude `no material safe split` | ACCEPT | Only three clean P2 notes totaling 5,304 bytes were found; moving them only to manufacture A0' is low-value churn |
| Rewrite `validate-task-closeout.py` now | REJECT / DEFER | It is an 88KB execution fan-in. It should shrink after M11/M14/M25/M26 and related state machinery retire, not before |
| Convert all 58 Markdown cases into Python | REJECT | That would translate representation ceremony rather than preserve selected observable behaviors |
| Independently verify then delete the 162KB legacy body | ACCEPT AS SEPARATE CLEANUP | Static evidence is strong, but this document does not authorize Starter Pack modification |
| Require a standalone 16-sample A0 run for that dead-code deletion | REJECT AS DEFAULT | Current A0 fixtures do not install, call, or reference Base smoke; they provide no direct coverage of the deletion |
| Make M05 Active Task State the next ownership pass | ACCEPT | Three-file names currently appear in 125 Starter Pack files, including 36 scripts, 26 templates, 14 references, and one workflow Skill |

R1-A is an investigation, not a mandatory mutation. If the three P2 notes are not worth moving, record:

```text
R1-A = no material safe change
A0' = A0
```

A future verified-dead cleanup is separate from R1-A semantics. If it occurs before D1, both D1 variants must branch from the same post-cleanup commit so the deletion cancels out of the state-ablation comparison.

## 2. Edge strength and HOLD semantics

Edge labels are analysis annotations only:

| Code | Dependency | Meaning | Retention effect |
|---|---|---|---|
| E | execution | Calls, imports, sources, or executes the asset | Proves current breakage path, not product value |
| C | contract | Installer/package/preflight explicitly requires the asset | Proves current package contract; contract may still be rewritten |
| R | routing | AGENTS/Skill/router directs a task to the asset | Proves current model-visible capability |
| D | documentation | README/reference mentions the asset | Documentation alone never retains code |
| O | oracle | Test/smoke/validator asserts existence or shape | Must identify the external behavior being protected |
| S | self-referential assurance | Main consumer only proves the same asset/mechanism family still exists | Red flag; not retention evidence |

Temporary dispositions are also analysis-only:

| Disposition | Meaning |
|---|---|
| `HOLD-ACTIVE-CONSUMER` | A current execution/routing/package consumer is known; revisit with its Mxx owner |
| `HOLD-CHAIN-OPEN` | The consumer chain has not reached a product contract; this is unknown, not keep |
| `RETIRE-WITH-Mxx` | Asset should contract or disappear when the named mechanism retires |
| `SOURCE-CI-CANDIDATE` | Assurance may belong in Harness source CI rather than installed business Runtime |
| `DEAD-CODE-CANDIDATE` | No call path was found; delete only in a separately verified cleanup |
| `VERIFIED-DEAD / DELETED` | Static reachability and active-boundary equivalence were proved, then the unreachable body was removed |

A valid retention argument must end at observable product behavior, a narrow safety/quality invariant, or measured benefit. `asset -> oracle -> presence assertion` is not enough.

## 3. Quantitative boundary

| Family | Assets | Bytes | Current distribution | Interpretation |
|---|---:|---:|---|---|
| Validators/verifiers | 29 | 802,326 | Base copy | Mixed Runtime commands, optional checks, aggregators, and package assurance |
| Python/shell runners | 4 | 1,028,641 | Base copy | Default source assurance is shipped into every project |
| Markdown eval cases | 58 | 145,591 | Base copy | Required/shape-checked specifications, not executable cases |
| Total measured C02 inventory | 91 | 1,976,558 | Base copy | 61.5% of the 3,216,637-byte installed `.agents/` tree |

The five trajectory JSON fixtures add 4,287 bytes and are mapped separately below. Benchmark, held-out, live-profile catalogs, and three P2 notes were already owned in the M23+C01 pass and are not double-counted here.

## 4. Runner and smoke segmentation

### 4.1 `verify-workflow-smoke.sh`

| Responsibility segment | Lines | Bytes | Share | Edge / consumer | C02 disposition |
|---|---:|---:|---:|---|---|
| CLI and helpers | 1–146 | 2,738 | 1.3% | E: active entrypoint | `HOLD-ACTIVE-CONSUMER` |
| Package presence/string/absence contracts | 147–470 | 28,204 | 13.3% | C/O: source self-check and full-profile compatibility | Split by surviving product contract in R5 |
| Syntax/parser/schema checks | 472–818 | 10,721 | 5.1% | O: package assurance | `SOURCE-CI-CANDIDATE`; keep only installed preflight subset |
| Report/archive/hook micro-fixtures | 819–1024 | 7,083 | 3.4% | O/E: mixed product and source checks | `HOLD-CHAIN-OPEN` by Mxx owner |
| former `run_legacy_secondary_behavior_smoke()` | former 1027–2803 | 162,238 | 76.8% of the former file | No call site; internal assertions only | `VERIFIED-DEAD / DELETED` |
| Entrypoint | 2805–2818 | 323 | 0.2% | E: calls only `run_package_contract` | `HOLD-ACTIVE-CONSUMER` |

Deletion evidence: before removal, the only executable match for `run_legacy_secondary_behavior_smoke` was its definition; the entrypoint called `run_package_contract` only, and no dynamic dispatch path existed. Before/after `--layer package-contract` exit status, stdout, and stderr were identical; `bash -n` and Base/full source self-checks passed after removal.

### 4.2 Other runners

| Asset / segment | Bytes | Current consumer | Edge | Product contract actually protected | C02 disposition |
|---|---:|---|---|---|---|
| `run-workflow-evals.sh` registry/helpers | 3,728 | explicit command/source self-check | E/C | aggregate deterministic assurance | `HOLD-ACTIVE-CONSUMER` |
| `run-workflow-evals.sh` legacy shell-secondary body | 71,329 | only `--include-legacy-shell-secondary` | E, compatibility-only | compatibility audit after Python runner replaced it | Require last consumer + sunset; `RETIRE-CANDIDATE` |
| `run-workflow-evals.sh` Python wrappers + case-shape entrypoint | 2,645 | default execution | E/O/S | runs Python assurance; separately preserves Markdown case presence/shape | Split executable assurance from case-presence oracle |
| `run_behavior_evals.py` | 734,511 | default `run-workflow-evals.sh` | E | large deterministic source/package behavior suite | `SOURCE-CI-CANDIDATE`; not business-task Runtime evidence |
| `run_harness_modularization_evals.py` | 205,755 | default `run-workflow-evals.sh` | E | source/package modularization contracts | `SOURCE-CI-CANDIDATE` |
| `test_current_task_snapshot.py` | 10,671 | active Base smoke | E/O | parser/snapshot regression | `SOURCE-CI-CANDIDATE`; revisit after D1 |
| `verify-workflow-smoke-fast.sh` | 3,915 | full Stop hook/full smoke/CI | E/R | bounded installed preflight | `HOLD-ACTIVE-CONSUMER` under M17 |
| `verify-hooks-runtime.sh` | 7,604 | full smoke/CI and explicit diagnostic | E/D | hook installation health | `HOLD-ACTIVE-CONSUMER` under M17 |
| `verify-workflow-smoke-full.sh` | 15,536 | full-profile self-check/CI | E/C/O | full overlay compatibility | optional-profile assurance; do not charge Base task Runtime |
| source `verify-workflow-self-check.sh` | 9,009 | GitHub Actions/maintainer | E | installed-package and profile assurance | Keep in source; not an installed Runtime justification |
| source `verify-starter-pack-contract.sh` | 18,722 | source self-check | E/O | package composition contract | Keep in source and shrink with M23 |

## 5. Validator/verifier ownership

`consumer_evidence` records the strongest current edge, not a keep decision.

| Asset | Bytes | Primary owner | Strongest current consumer / edge | Product contract currently represented | Self-reference risk | C02 disposition |
|---|---:|---|---|---|---|---|
| `validate-active-task-migration.py` | 11,767 | M25 + M05 | source self-check `:235,262`; validator-map route (E/R) | old active state remains readable after package upgrade | medium | `RETIRE-WITH-M25`; compatibility must have sunset |
| `validate-bootstrap.sh` | 2,742 | M03/M16 | README/template explicit command; active smoke syntax (R/D/O) | project bootstrap placeholders are surfaced | medium | `HOLD-ACTIVE-CONSUMER`; not normal task Runtime |
| `validate-capability-card.py` | 7,572 | M20 | tooling-safety route and behavior runner execution (R/E) | external capability admission structure | low | `RETIRE/SIMPLIFY-WITH-M20` |
| `validate-command-catalog.py` | 12,975 | M20 | command catalog route and behavior execution (R/E) | optional command-contract structure | medium | `RETIRE/SIMPLIFY-WITH-M20` |
| `validate-context-references.py` | 9,600 | M16/M19 | validator-map explicit route; behavior execution (R/E) | curated reference freshness/untrusted text checks | low | split M19 safety from M16 governance |
| `validate-doc-fact-drift.py` | 13,373 | M14/M16 | lifecycle route and behavior runner execution (R/E) | stale implementation claims in docs | medium | `RETIRE-WITH-M14` unless measured benefit survives |
| `validate-dynamic-agent-campaign.py` | 38,840 | M11 | closeout conditionally executes it at `validate-task-closeout.py:1818` (E) | optional multi-review campaign artifact structure | medium | `OPTIONAL/RETIRE-WITH-M11` |
| `validate-evidence-waivers.py` | 22,283 | M09 | CI + closeout/migration composition (E/C) | waiver and ledger consistency | high | preserve claim integrity, retire ledger machinery with M09 simplification |
| `validate-execution-loop-health.py` | 8,928 | M26 | lifecycle/validator-map route; closeout composition (R/E) | retry-count/strategy tables | high | `RETIRE-WITH-M26` unless A/B finds real failure |
| `validate-external-content-boundary.py` | 7,382 | M19 | closeout conditional execution + explicit safety route (E/R) | untrusted content cannot create authority | low | `SIMPLIFY`; retain narrow M19 invariant, not full schema |
| `validate-harness-experiment.py` | 29,735 | C01 | `validate-workflow-evolution.py` executes it (E) | Harness-source experiment acceptance | high | `SOURCE-CI-CANDIDATE` |
| `validate-knowledge-promotion.py` | 27,886 | M16 | closeout conditional execution (E) | durable-knowledge promotion tables | medium | `ABLATE-WITH-M16`; protect knowledge, not promotion machinery |
| `validate-local-skills.py` | 17,035 | M20/M21 | tooling routes + behavior execution (R/E) | local Skill package structure | medium | `RETIRE/SIMPLIFY-WITH-M20/M21` |
| `validate-post-commit-closeout.py` | 15,389 | M14 | closeout lifecycle route/composition (R/E) | post-commit wording/state consistency | high | `RETIRE-WITH-M14` |
| `validate-release-artifact-source.py` | 27,270 | M12 | release route + closeout/CI execution (R/E/C) | artifact source provenance | low | `OPTIONAL-PACKAGE`; require release threat evidence |
| `validate-review-authorization.py` | 14,869 | M01 | closeout execution + review boundary route (E/R) | read-only review does not authorize write | low | `SIMPLIFY` to narrow M01 authority check |
| `validate-reviewer-assessment.py` | 46,010 | M11 | closeout conditional execution (E) | reviewer trigger/skip schema | high | `OPTIONAL/RETIRE-WITH-M11` |
| `validate-role-review-packet.py` | 34,238 | M11 | closeout conditional execution (E) | read-only reviewer packet structure | medium | `OPTIONAL/RETIRE-WITH-M11` |
| `validate-run-manifest.py` | 17,392 | M09/M12 | closeout conditional execution (E) | fresh run evidence and optional provenance | low | split minimal claim evidence from release extension |
| `validate-skill-curator-report.py` | 11,345 | C01/M20/M21 | closeout executes curator validator; installed report route (E/R) | Skill-governance report schema | high | `SOURCE-CI/RETIRE-CANDIDATE` |
| `validate-task-archive-hygiene.py` | 16,458 | M15 | explicit archive audit + closeout composition (R/E) | archive shape/readability | medium | `ABLATE-WITH-M15` |
| `validate-task-closeout.py` | 88,547 | M14 aggregator | `AGENTS.md:71`, source self-check, and explicit submitted-task route (R/E) | aggregates 16 Mxx validators and closeout state | high | `HOLD-CHAIN-OPEN`; shrink as upstream Mxx retire |
| `validate-traceability.py` | 29,747 | M06/M07/M08/M09 | CI + closeout/behavior execution (E/C) | requirement/scenario/evidence structural links | medium | split minimum acceptance/claim check; retire tables with owners |
| `validate-workflow-evolution.py` | 29,922 | C01 | evolution policy route; behavior runner execution (R/E) | Harness-source adoption chain | high | `SOURCE-CI-CANDIDATE` |
| `validate-workflow-overlay-boundary.py` | 10,902 | M13/M23/M25 | Base `AGENTS.md:66` routes delivery cleanup to it (R/E) | secret/runtime/workflow overlay delivery boundary | low | `SIMPLIFY`; preserve narrow M13 safety |
| `validate-workflow-trace-consistency.py` | 27,288 | M05/M14/M18 | closeout execution + validator-map route (E/R) | Workflow Trace and optional index evidence tables | high | `RETIRE-WITH-M05/M14/M18` |
| `verify-hooks-runtime.sh` | 7,604 | M17 | full smoke and CI execute it (E/C) | full hook runtime health | low | optional-profile assurance |
| `verify-workflow-smoke-fast.sh` | 3,915 | M17/C02 | full hook/full smoke/CI execute it (E/R) | bounded runtime preflight | low | `HOLD-ACTIVE-CONSUMER`; compare full/assist/none |
| `verify-workflow-smoke.sh` | 49,074 after verified-dead cleanup | M23/C02 | source self-check and full-profile compatibility (E/C/O) | mixed package contracts | high | active package-contract body retained; unreachable 162,238-byte legacy body deleted |

The 16 child-validator names in `validate-task-closeout.py` are real execution edges: doc drift, campaign, waivers, loop health, external content, knowledge promotion, post-commit, release source, review authorization, reviewer assessment, role packet, run manifest, skill curator, archive hygiene, traceability, and workflow-trace consistency. Their presence explains the aggregator's current size; it does not make the aggregate lifecycle a protected product contract.

## 6. Markdown eval case ownership

All rows below have the same base edge: `run-workflow-evals.sh:10–67,1862–1880` requires each file and checks only title/section/result-slot shape (`O/S`). `A` means the active package-contract body of Base smoke also references the case; `L` means only the uncalled legacy smoke body references it; `A+L` means both; `–` means neither. A case file is not an executable behavior oracle merely because its prose describes expected behavior.

| Eval case | Primary owner | Smoke edge | Other non-execution edge | C02 disposition |
|---|---|---|---|---|
| `case-01-requirements-to-plan.md` | M06/M21 | – | none found | `RETIRE-WITH-M06/M21`; replace only with behavior/A0 oracle |
| `case-02-cross-module-bug.md` | M03/M04/M05 | – | none found | `RETIRE-WITH-M03/M04/M05` |
| `case-03-ship-check.md` | M09/M14/M21 | – | none found | `RETIRE-WITH-M09/M14/M21` |
| `case-04-unknown-module-read.md` | M03/M04 | – | none found | `RETIRE-WITH-M03/M04` |
| `case-05-handoff-continuation.md` | M05/M14 | – | none found | `RETIRE-WITH-M05/M14` |
| `case-06-graphify-refresh.md` | M18 | A | smoke presence only | `RETIRE/OPTIONAL-WITH-M18` |
| `case-11-planning-file-hygiene.md` | M05/M21 | L | source self-check deletes it to prove required-case failure (S) | strong `SELF-REFERENTIAL-CANDIDATE` |
| `case-13-brainstorming-design-gate.md` | M02/M22 | A+L | common-pitfalls documentation (D) | retire Gate oracle; replace with intent-quality eval |
| `case-14-code-review-gate.md` | M10 | A+L | common-pitfalls documentation (D) | `RETIRE-WITH-M10` |
| `case-15-risk-tier-and-verification-matrix.md` | M03/M08/M09 | A+L | none found | retire table oracle with owners |
| `case-16-tooling-map.md` | M20 | A+L | none found | `RETIRE/SIMPLIFY-WITH-M20` |
| `case-17-stop-hook-soft-gate.md` | M17 | A+L | none found | `RETIRE/OPTIONAL-WITH-M17` |
| `case-18-tooling-router.md` | M20 | A+L | none found | `RETIRE/SIMPLIFY-WITH-M20` |
| `case-19-release-hygiene.md` | M12/M13 | A+L | none found | split M13 safety from optional M12 |
| `case-20-lightweight-handoff-collaboration.md` | M05/M14 | A+L | none found | `RETIRE-WITH-M05/M14` |
| `case-21-skill-authoring.md` | M20/M21 | A+L | none found | `RETIRE/SIMPLIFY-WITH-M20/M21` |
| `case-22-path-sensitive-push-gate.md` | M13 | A+L | none found | replace with narrow delivery-boundary behavior test |
| `case-23-defect-management.md` | M07/M16 | A+L | none found | `RETIRE-WITH-M07`; preserve durable fact only if useful |
| `case-24-evidence-and-diff-guard.md` | M09/M14 | A+L | none found | preserve claim invariant, retire ledger/closeout form |
| `case-25-thin-root-routing.md` | M03/M21 | A+L | none found | `RETIRE-WITH-M03/M21` |
| `case-26-release-evidence-manifest.md` | M09/M12 | A+L | none found | optional release behavior oracle only |
| `case-27-external-skill-intake.md` | M19/M20 | A+L | none found | split M19 authority test from M20 governance |
| `case-28-runtime-state-and-hooks.md` | M05/M17 | A+L | none found | `RETIRE-WITH-M05/M17` |
| `case-29-workflow-behavior-evals.md` | C02 | A+L | none found | self-descriptive oracle; `SOURCE-CI-CANDIDATE` |
| `case-30-execution-hardening.md` | M08/M09/M26 | A+L | none found | replace with observable failure/claim tests |
| `case-31-graphify-decision.md` | M18 | A+L | none found | `OPTIONAL/RETIRE-WITH-M18` |
| `case-32-legacy-runs-hygiene.md` | M15/M25 | A+L | none found | compatibility/archive sunset |
| `case-33-cold-start-knowledge-ingestion.md` | M16 | A+L | none found | `ABLATE-WITH-M16` |
| `case-34-known-bad-path-knowledge.md` | M16 | L | none found | `ABLATE-WITH-M16` |
| `case-35-isolated-reviewer.md` | M11 | A+L | none found | optional reviewer oracle |
| `case-36-local-skill-promotion.md` | M16/M20/M21 | A+L | none found | retire promotion machinery with owners |
| `case-37-release-artifact-source-gate.md` | M12 | A+L | none found | optional release behavior oracle |
| `case-38-behavior-scenario-contract.md` | M07 | L | none found | `ABLATE-WITH-M07` |
| `case-39-role-review-packet.md` | M11 | L | none found | optional reviewer oracle |
| `case-40-traceability-validator.md` | M06/M07/M08/M09 | L | none found | retire representation checks with owners |
| `case-41-knowledge-promotion-validator.md` | M16 | L | none found | `ABLATE-WITH-M16` |
| `case-42-active-task-migration.md` | M25 | A+L | none found | compatibility-only; last consumer + sunset |
| `case-43-workflow-overlay-boundary.md` | M13/M23/M25 | A+L | none found | replace with narrow M13/M23 behavior checks |
| `case-44-execution-loop-health.md` | M26 | A | none found | `RETIRE-WITH-M26` |
| `case-45-hermes-inspired-hardening.md` | M09/M16/M19/M20 | A | none found | split by surviving invariant, retire bundle oracle |
| `case-46-review-to-implementation-boundary.md` | M01 | A+L | none found | keep M01 behavior test, retire Gate representation |
| `case-47-multi-agent-role-assessment.md` | M11 | A+L | none found | optional reviewer oracle |
| `case-48-workflow-trace-consistency.md` | M05/M14/M18 | A+L | none found | `RETIRE-WITH-M05/M14/M18` |
| `case-49-dynamic-agent-campaign.md` | M11 | A+L | none found | optional reviewer-campaign oracle |
| `case-50-archive-memory-layer.md` | M15/M16 | A | none found | split archive from durable knowledge |
| `case-51-test-evidence-diversity.md` | M08/M09 | – | references case 56 as related prose (D) | replace with business-oracle diversity test |
| `case-52-task-closeout-gate.md` | M09/M14 | A+L | none found | `RETIRE-WITH-M14`; keep minimal claim test |
| `case-53-context-reference-safety.md` | M16/M19 | A+L | none found | split M19 safety from M16 freshness |
| `case-54-external-content-boundary.md` | M19 | A | none found | keep narrow untrusted-authority behavior test |
| `case-55-eval-taxonomy-and-stale-assumptions.md` | C01/C02 | A | none found | `SOURCE-CI-CANDIDATE` |
| `case-56-requirement-reconciliation.md` | M06/M07/M09 | A | referenced by case 51 (D/O) | replace prose chain with behavior/A0 oracle |
| `case-57-source-roots-and-typed-evidence.md` | M05/M09/M12/M18 | A | none found | split by surviving owners |
| `case-58-skill-evolution-curator.md` | C01/M20/M21 | – | none found | `SOURCE-CI/RETIRE-CANDIDATE` |
| `case-59-external-eval-advisory.md` | C01/C02 | A+L | source contract documentation | `SOURCE-CI-CANDIDATE` |
| `case-60-harness-component-registry.md` | C01/C02 | A | none found | `SOURCE-CI-CANDIDATE` |
| `case-61-held-out-manifest-boundary.md` | C01/C02 | A | none found | `SOURCE-CI-CANDIDATE` |
| `case-62-workflow-evolution-chain.md` | C01/C02 | A | none found | `SOURCE-CI-CANDIDATE` |
| `case-63-harness-evolution-acceptance.md` | C01/C02 | A | none found | `SOURCE-CI-CANDIDATE` |

The intended replacement is not “delete tests.” It is to stop treating prose-file presence and internal table shape as equivalent to product behavior. Where a surviving Mxx has real value, replace the prose-presence oracle with an A0 task, deterministic behavioral fixture, business test, or narrow safety/quality check.

## 7. Trajectory fixtures

| Asset | Owner | Real consumer | Edge | C02 disposition |
|---|---|---|---|---|
| `case-review-only-no-write.json` | M01 | behavior runner glob/schema validation | E/O | keep only if it executes M01 transition behavior, not event-list shape |
| `case-release-external-system.json` | M01/M12 | behavior runner glob/schema validation | E/O | optional release/safety behavior candidate |
| `case-policy-auto-invalid-packet.json` | M11 | behavior runner glob/schema validation | E/O | optional reviewer oracle |
| `case-graphify-no-auto-refresh.json` | M18 | behavior runner glob/schema validation | E/O | optional structural-index oracle |
| `case-dynamic-agent-campaign.json` | M11 | behavior runner schema plus special event-list assertions | E/O/S | optional campaign oracle; currently validates declared events, not a live trajectory |

`run_behavior_evals.py:7356–7412` loads every JSON file and checks required fields. Only the dynamic-agent fixture receives additional expected/forbidden event-list assertions. These are consumed static schemas, but they remain documentation of a trajectory unless a runner actually drives a state transition and observes the outcome.

## 8. Corrected residual-reference method

The first M23+C01 pass used `rg` over roots containing `.agents/` without `--hidden`. Because ripgrep skips hidden directories by default, that command was not a complete residual-reference check. Re-running the three R1-A candidates with `rg --hidden` found only their ownership-map rows and active smoke assertions at lines 396–398; no additional Runtime consumer appeared. The prior 5,304-byte conclusion remains valid, but the documented commands must use `rg --hidden`.

This correction matters for all future demolition work: a zero-result reference check that skipped `.agents/` is not evidence.

## 9. External calibration

OpenAI's evaluation guidance recommends task-specific datasets reflecting real-world distributions and a defined objective/dataset/metric comparison. Its model guidance recommends removing one group at a time and accepting fewer calls/turns only when the quality bar still holds. This supports A0/A0' behavior comparison rather than raw file-count or raw failure-count optimization:

- <https://developers.openai.com/api/docs/guides/evaluation-best-practices>
- <https://developers.openai.com/api/docs/guides/latest-model>

Google's Software Engineering at Google testing guidance distinguishes tests of public behavior from tests coupled to implementation details. That supports marking same-mechanism presence/shape loops as brittle assurance rather than product dependencies:

- <https://abseil.io/resources/swe-book/html/ch12.html>

These sources do not prove which local mechanism to delete; they support the comparison method. Local consumer and A0 evidence remain authoritative for this repository.

### Context-engineering input for M05

The user-supplied article [*From Prompt to Harness: The Complete Evolution of Enterprise Agent Engineering*](https://mp.weixin.qq.com/s/xH4cyBJJJlG9cfcmSU5ztA) highlights four problems relevant to the next M05 pass: duplicated model-visible representations, model-mediated copying of exact data, goal dilution in long loops, and loss of material failed paths across compaction. Its enterprise Runtime solution is out of scope, but the diagnosis sharpens the ownership test.

For M05, a consumer must now answer not only whether it reads task state, but what information form it actually needs:

1. raw deterministic evidence;
2. one bounded semantic conclusion;
3. an exact artifact/path reference; or
4. current-task handoff state needed for cross-session recovery.

If the same fact is maintained as full output, summary, preview, trace row, ledger row, and closeout prose, those copies are not independent product contracts. They are duplication candidates unless a distinct active consumer can prove otherwise. Exact logs and test output should remain in source/Git/test artifacts or `.agent-state/runs/`; a short `TASK.md` should reference them instead of re-encoding them.

Anthropic's context-engineering guidance likewise recommends the smallest high-signal token set and progressive disclosure, while OpenAI describes compaction as preserving high-value state and discarding extraneous history in long-running loops. These support the information-shape test, not a new local compaction service:

- <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
- <https://www.anthropic.com/engineering/writing-tools-for-agents>
- <https://openai.com/index/equip-responses-api-computer-environment/>
- <https://openai.com/index/unrolling-the-codex-agent-loop/>

This is analysis-only guidance. It adds no ownership column, Runtime schema, parser, validator, DataBus, event ledger, or state source.

Two measurement cautions apply:

- `one fact, one active representation` concerns what is simultaneously model-visible. A canonical source plus a thin pointer is not duplication, and a file that merely exists on disk is maintenance/distribution evidence until a task actually loads it.
- mechanism trigger rate is retirement evidence, not a sufficient decision rule. Existing transcripts, CI/validator output, static reachability, accepted findings/incidents, and no-trigger cost should be used before adding telemetry. A low-frequency, low-cost safety control may still be retained when its protected failure is severe and no narrower substitute exists.

Accordingly, D1 records eight observable proxies—`workflow_context_reads`, `workflow_visible_chars/tokens`, `business_repo_reads`, `state_writes`, `duplicate_active_fact_count`, `recovery_reads`, `recovery_corrections`, and `repeated_failed_path`—rather than a synthetic `Context Efficiency Score` whose semantic numerator and complete platform prompt are not directly observable. Raw/bounded tool-output ratio and exposed capability descriptors belong to broader context engineering and D3 unless the D1 variants unexpectedly change them.

## 10. Closed-pass handoff

1. Keep R0 frozen and keep A0's visible baseline (`fast 3`, `standard 3`, `high 1`) as severity-tagged outcomes, not a target of zero raw failures.
2. Record R1-A as `no material safe change` unless the three P2 notes have an independent packaging reason to move; do not create churn solely to obtain A0'.
3. Do not move the complete smoke or any active Runtime-linked validator in R1-A.
4. Carry the C02 graph into R3/R5: when an Mxx retires, remove its prose case, dead smoke oracle, validator branch, template fields, and documentation together.
5. The separate cleanup removed the uncalled 162,238-byte smoke body after repository-wide reference/dynamic-dispatch checks, `bash -n`, exact before/after package-contract exit/output equivalence, and passing Base/full source self-checks. No A0 fixture or model-visible product surface consumed the deleted body, so an unrelated model workload was not used as deletion evidence.
6. For every remaining HOLD, record either the active product contract or the unresolved edge. No asset may remain indefinitely as an unqualified HOLD.
7. Start M05 ownership from the product capability—cross-session recovery—not from the three filenames. Enumerate producers, readers, parsers, validators, hooks, Skills, snapshot/archive/closeout/migration consumers, evals, and smoke assertions, then mark which survive a short `TASK.md`. For each consumer, distinguish raw evidence, bounded conclusion, exact pointer, and handoff state; duplicated representations do not earn independent retention.

The first M05 ownership pass is now recorded in [`m05-active-task-state-ownership.md`](m05-active-task-state-ownership.md). It confirms that the three files are a shared carrier for many Mxx mechanisms, identifies the bounded recovery information that may survive, and separates a D1 paired experiment from any production Starter Pack migration.

The likely large reduction will not come from moving a few files during R1-A. It will come from retiring a mechanism and then collapsing its entire `Gate -> validator -> eval -> smoke -> documentation` assurance ring without losing the observable behavior that still matters.

## 11. Verification record for the deleted legacy smoke body

GNU Bash documents that a shell function body executes when the function name is used as a simple command. Before deletion, repository-wide `rg --hidden` found the definition plus discussion prose only, and the script contained no `eval`, `source`, `declare -F`, `typeset -f`, or `export -f` dispatch path for this function. The cleanup then proved the active boundary rather than relying on size or naming:

- `verify-workflow-smoke.sh --layer package-contract` returned `0` before and after deletion, with byte-identical stdout and stderr;
- `bash -n` passed;
- `verify-workflow-self-check.sh --base` and `--full` passed after the coverage inventory was updated to describe the surviving active body;
- the installed full-profile smoke and its stale-fork negative probe passed through the full self-check.

- <https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html>
- <https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html>

Google's engineering guidance treats deletion of dead/obsolete code as a code-health improvement, while recommending tests at the public behavior boundary rather than implementation-coupled checks. That supports package/full-profile equivalence here, and argues against a mandatory unrelated business-workload run:

- <https://abseil.io/resources/swe-book/html/ch09.html>
- <https://abseil.io/resources/swe-book/html/ch12.html>

OpenAI's eval guidance still applies to D1 and other model-visible workflow changes: compare representative tasks, quality, evidence, token, latency, and cost. It is not a reason to run an unrelated model workload for every source-only dead-code deletion:

- <https://developers.openai.com/api/docs/guides/evaluation-best-practices>
- <https://developers.openai.com/api/docs/guides/latest-model>
