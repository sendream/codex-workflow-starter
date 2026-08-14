# M23 + C01 Asset Ownership Graph — Pass 1

> Status: frozen first-pass demolition map  
> Scope: Package / Distribution Composition (M23) plus Harness evolution/research cluster (C01)  
> Runtime status: experiment artifact only; not a dependency database, package manifest, Gate, or validator  
> Baseline: `c8d85ff0`

## Result

This pass found 25 scoped assets:

| Classification | Count | Initial action |
|---|---:|---|
| Clean source-only inside the Base copy | 3 | Eligible for R1-A move after residual-reference check |
| Runtime-linked or shared installed asset | 17 | Hold; moving now changes installed capability or creates dangling references |
| Source/installer composition controller | 5 | Keep in source; use as M23 ownership/verification surface |

The three current clean candidates total only 5,304 bytes. The larger C01-looking reports and catalogs are not clean source-only today: Starter Pack documentation, `context-select.py`, workflow-source references, closeout, or explicit report commands make them installed capabilities. Therefore R1-A must not pre-classify an asset by name or directory. The next C02 pass is required before claiming a material Base reduction.

## Ownership rows

| asset | asset_family | primary_mechanism | shared_mechanisms | distribution_scope | activation_mode | runtime_or_source_only | model_visible_if_triggered | producer | consumers | consumer_evidence | candidate_action | last_consumer | residual_reference_check | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `starter-pack/scripts/apply-starter-pack.sh` | package-composer | M23 | M17,M24,M25 | source/installer; not copied | explicit install/upgrade | installer | no | Harness source maintainer | end user; source CI; profile renderer | `apply-starter-pack.sh:118,487,769` resolves and copies the complete project tree; `.github/workflows/workflow-contract.yml:66,128,131,143` invokes it | KEEP-SOURCE | installer entry point | `rg --hidden -n 'apply-starter-pack.sh' starter-pack .github` | Owns what is copied; generated caches are already skipped at line 498 |
| `starter-pack/workflow.manifest.yaml` | package-profile-manifest | M23 | M17,M24 | source/installer; not copied directly | full/assist hook rendering | installer | no | Harness source maintainer | `apply-starter-pack.sh`; `render-hooks.py`; source CI | `apply-starter-pack.sh:120,695,704`; `verify-starter-pack-contract.sh:49,71,133`; CI `workflow-contract.yml:119` | KEEP-SOURCE | hook/profile renderer | `rg --hidden -n 'workflow.manifest' starter-pack .github` | Not a business task-state source |
| `starter-pack/scripts/verify-starter-pack-contract.sh` | package-contract | M23 | C02,M24 | source only | source CI/self-check | source-only controller | no | Harness source maintainer | source self-check; GitHub Actions | `verify-workflow-self-check.sh:292`; `workflow-contract.yml:97` syntax checks it | KEEP-SOURCE | source package CI | `rg --hidden -n 'verify-starter-pack-contract' starter-pack .github` | Its required-file assertions must shrink with the package |
| `starter-pack/scripts/verify-workflow-self-check.sh` | source-self-check | M23 | C02,M17,M24 | source only | explicit/CI | source-only controller | no | Harness source maintainer | GitHub Actions; maintainers | `workflow-contract.yml:20,60`; script lines 160–181 apply and check full; line 295 calls Base package-contract smoke | KEEP-SOURCE | source CI | `rg --hidden -n 'verify-workflow-self-check' starter-pack .github` | Shared with C02; not proof that every installed oracle must remain |
| `starter-pack/README.md` | package-documentation | M23 | C01,M17,M20 | source package; not copied by project tree | human install/use | source-only controller | human-visible | Harness source maintainer | installer users; report users | lines 356,358,686 document workflow-value, benchmark, and skill-curator reports as explicit installed capabilities | KEEP-SOURCE/REWRITE-WITH-PACKAGE | package user | `rg --hidden -n -e 'workflow-value-report' -e 'harness-benchmark-report' -e 'skill-curator-report' starter-pack/README.md` | Proves several reports are product capabilities today, not clean source-only assets |
| `starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py` | installed-package-boundary | M23 | M20,M25,C02 | Base copy | explicit package/workflow-source check | runtime-linked | no | Harness source maintainer | installed validator; source smoke/evals | lines 29,62,68 require `evolution-experiments.md`, `validate-workflow-evolution.py`, and `skill-curator-report.py` | HOLD-SHARED | unresolved: installed boundary + C02 | `rg --hidden -n 'validate-workflow-overlay-boundary' starter-pack .github` | Moving its required assets now changes the installed package contract |
| `starter-pack/project/.agents/references/harness-components.md` | mechanism-registry | C01 | M05,M08-M16,C02 | Base copy | explicit workflow-source/evolution | runtime-linked | yes, on workflow-source tasks | Harness source maintainer | `workflow-value-report.py`; `run_manifest_contract.py`; smoke/evals | `workflow-value-report.py:1541`; `harness_components.py` consumers include reports/validators; `validator-map.md:73` | HOLD-RUNTIME | unresolved: report/runtime contract + C02 | `rg --hidden -n 'harness-components.md' starter-pack/project/.agents` | Reference-only but still an installed explicit capability |
| `starter-pack/project/.agents/references/workflow/evolution-experiments.md` | evolution-policy | C01 | M03,M05,M09,M16,C02 | Base copy | context-routed workflow-source task | runtime-linked | yes | Harness source maintainer | `context-select.py`; `workflow-details.md`; reports/validators | `context-select.py:215,410-411`; `workflow-details.md:97,151,157,160`; overlay validator line 29 | HOLD-RUNTIME | context route + explicit workflow-source path | `rg --hidden -n 'evolution-experiments.md' starter-pack/project` | Cannot move in R1-A without changing model-visible routed instructions |
| `starter-pack/project/.agents/templates/appendices/workflow-source-change-attribution.md` | workflow-source-template | C01 | M05,M14,C02 | Base copy | explicit workflow-source change | runtime-linked | yes | Harness source maintainer | `progress.core.md`; validator map; smoke | `progress.core.md:57`; `validator-map.md:74`; smoke lines 363,373–375,1156 | HOLD-RUNTIME | explicit workflow-source state consumer | `rg --hidden -n 'workflow-source-change-attribution.md' starter-pack/project/.agents` | Candidate for R3/R5 lifecycle retirement, not distribution-only R1-A |
| `starter-pack/project/.agents/scripts/harness_components.py` | shared-component-library | C01 | M05,M09,M11,M12,M15,M16,C02 | Base copy | imported by explicit reports/validators | runtime-linked/shared | no | Harness source maintainer | `workflow-value-report.py`; `held-out-manifest-report.py`; evolution validators; run-manifest contract | imports at `workflow-value-report.py:19`, `held-out-manifest-report.py:14`, `validate-workflow-evolution.py:15`, `validate-harness-experiment.py:14`, `run_manifest_contract.py:13` | HOLD-SHARED | multiple installed Python consumers | `rg --hidden -n 'harness_components' starter-pack/project/.agents/scripts` | A library name does not establish source-only status |
| `starter-pack/project/.agents/scripts/tool-surface-budget-report.py` | report-only-tooling | C01 | M20,M21,C02 | Base copy | explicit report | runtime-linked | indirectly, when requested | Harness source maintainer | installed user via validator map; behavior eval | `validator-map.md:67` documents exact installed command; behavior runner invokes it | HOLD-RUNTIME | explicit installed report capability | `rg --hidden -n 'tool-surface-budget-report.py' starter-pack` | Low frequency is not source-only |
| `starter-pack/project/.agents/scripts/harness-benchmark-report.py` | report-only-benchmark | C01 | C02 | Base copy | explicit report | runtime-linked | indirectly, when requested | Harness source maintainer | Starter README; benchmark catalog; behavior eval/smoke | `starter-pack/README.md:358`; `validator-map.md:68`; script line 101 consumes benchmark suite | HOLD-RUNTIME | explicit installed report capability | `rg --hidden -n 'harness-benchmark-report.py' starter-pack` | R1-A cannot move it while preserving installed capabilities |
| `starter-pack/project/.agents/evals/benchmark/harness-benchmark-suite.v1.json` | benchmark-catalog | C01 | C02 | Base copy | input to explicit report | runtime-linked | report output may be model-visible | Harness source maintainer | `harness-benchmark-report.py`; validator map; smoke/eval | report line 101; `validator-map.md:68`; smoke lines 1971–1975 | HOLD-RUNTIME | benchmark report input | `rg --hidden -n 'harness-benchmark-suite.v1.json' starter-pack` | Name contains eval, but it is runtime input to an installed report |
| `starter-pack/project/.agents/scripts/held-out-manifest-report.py` | report-only-held-out | C01 | M09,C02 | Base copy | explicit experiment planning | runtime-linked | indirectly, when requested | Harness source maintainer | `validate-workflow-evolution.py`; validator map; example manifest; smoke/evals | evolution validator line 323 calls it; `validator-map.md:69`; smoke lines 896–903 | HOLD-RUNTIME | explicit evolution validator + report | `rg --hidden -n 'held-out-manifest-report.py' starter-pack` | Cannot be moved before evolution path is simplified |
| `starter-pack/project/.agents/evals/held-out/held-out-manifest.example.json` | held-out-metadata-example | C01 | C02 | Base copy | default input to explicit report | runtime-linked | report output may be model-visible | Harness source maintainer | held-out report; validator map; smoke/eval | report lines 78,288; `validator-map.md:69`; smoke lines 323,400–402,898 | HOLD-RUNTIME | held-out report default input | `rg --hidden -n 'held-out-manifest.example.json' starter-pack` | Visible metadata example, not private held-out data |
| `starter-pack/project/.agents/scripts/live-eval-profile-report.py` | report-only-live-eval | C01 | M20,C02 | Base copy | explicit experiment planning | runtime-linked | indirectly, when requested | Harness source maintainer | verification policy; profile catalog; behavior eval | `verification-evidence.md:88`; report line 83; `validator-map.md:70` | HOLD-RUNTIME | explicit installed report capability | `rg --hidden -n 'live-eval-profile-report.py' starter-pack` | No default model call, but still an installed capability |
| `starter-pack/project/.agents/evals/live/live-eval-experiment-profiles.v1.json` | live-eval-profile-catalog | C01 | M20,C02 | Base copy | input to explicit report | runtime-linked | report output may be model-visible | Harness source maintainer | live-eval report; verification policy; behavior eval | report line 83; `verification-evidence.md:88`; `validator-map.md:70` | HOLD-RUNTIME | live-eval report input | `rg --hidden -n 'live-eval-experiment-profiles.v1.json' starter-pack` | Catalog-only does not mean source-only |
| `starter-pack/project/.agents/scripts/skill-curator-report.py` | report-only-skill-governance | C01 | M16,M20,C02 | Base copy | explicit skill/workflow-source review | runtime-linked | indirectly, when requested | Harness source maintainer | Starter README; validator map; overlay boundary; closeout surface | `starter-pack/README.md:686`; `validator-map.md:86`; overlay validator line 68; reviewer-governance line 153 | HOLD-RUNTIME | installed skill-governance + closeout | `rg --hidden -n 'skill-curator-report.py' starter-pack` | R3 may simplify capability; R1-A cannot silently remove it |
| `starter-pack/project/.agents/scripts/validate-skill-curator-report.py` | skill-report-validator | C01 | M16,M20,C02 | Base copy | explicit curator closeout | runtime-linked | no | Harness source maintainer | `validate-task-closeout.py`; validator map; smoke/evals | closeout line 965 invokes it; `validator-map.md:86`; smoke lines 198,431,753–756 | HOLD-RUNTIME | installed closeout consumer | `rg --hidden -n 'validate-skill-curator-report.py' starter-pack` | Shows curator is coupled to Runtime closeout today |
| `starter-pack/project/.agents/scripts/workflow-value-report.py` | workflow-ROI-report | C01 | M05,M09-M18,C02 | Base copy | context-routed explicit audit | runtime-linked | yes, when requested/referenced | Harness source maintainer | Starter README; evolution policy; closeout; human-decision surface | `starter-pack/README.md:356`; `evolution-experiments.md:33,92,135`; closeout lines 85,1008–1099 | HOLD-RUNTIME | installed report + closeout decision surface | `rg --hidden -n 'workflow-value-report.py' starter-pack/project starter-pack/README.md` | Large, but current consumers make it ineligible for distribution-only removal |
| `starter-pack/project/.agents/scripts/validate-harness-experiment.py` | evolution-acceptance-validator | C01 | M09,M23,C02 | Base copy | explicit workflow-source experiment | runtime-linked | no | Harness source maintainer | evolution policy; `validate-workflow-evolution.py`; validator map | `evolution-experiments.md:79`; evolution validator line 402; `validator-map.md:76` | HOLD-RUNTIME | explicit workflow-source acceptance path | `rg --hidden -n 'validate-harness-experiment.py' starter-pack/project` | Candidate for semantic retirement, not R1-A |
| `starter-pack/project/.agents/scripts/validate-workflow-evolution.py` | evolution-chain-validator | C01 | M05,M09,M23,C02 | Base copy | explicit workflow-source experiment | runtime-linked | no | Harness source maintainer | evolution policy; overlay boundary; validator map | `evolution-experiments.md:91`; overlay validator line 62; `validator-map.md:75` | HOLD-RUNTIME | explicit workflow-source validation path | `rg --hidden -n 'validate-workflow-evolution.py' starter-pack/project` | Also calls held-out and acceptance validators |
| `starter-pack/project/.agents/evals/optional/p2-tool-surface-budget-report.md` | optional-research-note | C01 | C02 | Base copy | none; smoke presence only | source-only | no, except broad search | Harness source maintainer | full package smoke only | only reference: `verify-workflow-smoke.sh:396` checks its heading | MOVE-SOURCE-R1A | smoke oracle | `rg --hidden -n 'p2-tool-surface-budget-report.md' starter-pack .github` | Clean candidate; remove corresponding smoke assertion or retarget it in same R1-A change |
| `starter-pack/project/.agents/evals/optional/p2-harness-benchmark-suite.md` | optional-research-note | C01 | C02 | Base copy | none; smoke presence only | source-only | no, except broad search | Harness source maintainer | full package smoke only | only reference: `verify-workflow-smoke.sh:397` checks its heading | MOVE-SOURCE-R1A | smoke oracle | `rg --hidden -n 'p2-harness-benchmark-suite.md' starter-pack .github` | Clean candidate; no installed report consumes this Markdown note |
| `starter-pack/project/.agents/evals/optional/p2-live-eval-experiment-profile.md` | optional-research-note | C01 | C02 | Base copy | none; smoke presence only | source-only | no, except broad search | Harness source maintainer | full package smoke only | only reference: `verify-workflow-smoke.sh:398` checks its heading | MOVE-SOURCE-R1A | smoke oracle | `rg --hidden -n 'p2-live-eval-experiment-profile.md' starter-pack .github` | Clean candidate; distinct from runtime-linked JSON profile catalog |

## R1-A groups after Pass 1

### Clean source-only

```text
.agents/evals/optional/p2-tool-surface-budget-report.md
.agents/evals/optional/p2-harness-benchmark-suite.md
.agents/evals/optional/p2-live-eval-experiment-profile.md
```

These may move out of `starter-pack/project/` only together with their smoke references. Moving them must not change default instructions, Skill descriptors, installed scripts, or report inputs.

### Shared / unresolved

```text
verify-starter-pack-contract.sh
verify-workflow-self-check.sh
validate-workflow-overlay-boundary.py
harness_components.py
harness-components.md
workflow-source-change-attribution.md
```

They have multiple source/runtime/assurance consumers. Hold until C02 and the relevant mechanism pass identify the last product contract.

### Runtime-linked

```text
evolution-experiments.md
tool-surface-budget-report.py
harness-benchmark-report.py + harness-benchmark-suite.v1.json
held-out-manifest-report.py + held-out-manifest.example.json
live-eval-profile-report.py + live-eval-experiment-profiles.v1.json
skill-curator-report.py + validate-skill-curator-report.py
workflow-value-report.py
validate-harness-experiment.py
validate-workflow-evolution.py
```

These are explicit or routed installed capabilities today. They may later become optional, source-only, rewritten, or retired, but not through distribution-only R1-A while A0' requires the same installed Runtime capabilities.

## Follow-on boundary

The closed C02 first pass is recorded in [`c02-assurance-ownership.md`](c02-assurance-ownership.md). It enumerates assurance assets one row per validator and eval case, separates execution/contract/routing/documentation/oracle/self-referential edges, and segments `verify-workflow-smoke.sh` by responsibility instead of treating the monolith as one retention unit. It authorizes no deletion. R1-A may legitimately conclude `no material safe change`; each remaining oracle must still be traced to its last surviving product contract.
