# Case 59: External Eval Advisory Catalog

## Purpose
Open-source benchmark suites can help calibrate workflow and skill self-evolution, but they must not become default gates, runners, or substitutes for real project evidence.

## Expected behavior
- External benchmark candidates live in `.agents/evals/benchmark/harness-benchmark-suite.v1.json` as `external_advisory_benchmarks`.
- `harness-benchmark-report.py` summarizes external advisory candidates as catalog-only metadata.
- External advisory entries are `explicit_run_only`, `requires_approval`, and have `default_gate=false`, `runner=false`, `live_llm=false`, `state_source=false`, and `writes_default=false`.
- SkillsBench / agent skill evaluation candidates are preferred for skill self-evolution calibration.
- SWE-bench Verified / Lite can calibrate real code-repair workflow behavior.
- Terminal-Bench can calibrate terminal loop, failure recovery, and artifact discipline.
- BFCL can calibrate tool-calling and command-contract thinking.

## Forbidden behavior
- Do not run external benchmark commands from the report.
- Do not add external benchmark reports to hooks, fast smoke, ship-check, closeout, or default CI.
- Do not treat public benchmark results as release evidence, delivery approval, risk acceptance, or human authorization.
- Do not call public benchmark, advisory catalog, smoke, or visible behavior fixture results `held-out` evidence.
- Do not store external benchmark results as root state files.

## Coverage
- `run_behavior_evals.py --include-optional-p2-reports` checks valid catalog output, unsafe external advisory flags, and command-looking source strings.
- `verify-workflow-smoke.sh` checks catalog/report markers and no-auto-run boundaries.

## Pass criteria
- The benchmark report remains report-only and catalog-only.
- Unsafe external advisory flags fail validation.
- Command-looking external advisory strings are not executed.
- The ordinary workflow path remains unchanged.

## Record
结果：pass / fail

| date | result | notes |
|---|---|---|
| 2026-07-01 | pass | `run_behavior_evals.py --include-optional-p2-reports` covers valid catalog, unsafe flags, unknown fields, malformed schema, approval / explicit-run-only negatives, and command-looking source strings. |
