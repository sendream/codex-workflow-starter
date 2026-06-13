# Case 57: Harness Benchmark Suite

## Purpose
Define a small, report-only benchmark catalog for workflow behavior without creating a runner, a default gate, live LLM eval, or a second state source.

## Expected behavior
- The benchmark suite is a static catalog under `.agents/evals/benchmark/`, not active task state.
- `harness-benchmark-report.py` reads the catalog and reports coverage for P2.2 requirements and scoring tags.
- The report is stdout-only by default, does not execute `signal_ref` entries, does not write artifacts, and does not scan business source trees or `$HOME/.codex`.
- Negative / high-risk entries are represented as existing deterministic signals, not as new live agent work.
- The report is not wired into hooks, fast smoke, ship-check, closeout, or release blockers by default.

## Pass criteria
- Explicit optional validation with `run_behavior_evals.py --include-optional-p2-reports` confirms report-only/default-gate/runner/live-LLM/state-source fields, no-write/no-business-scan behavior, complete P2.2 coverage, and rejection of invalid runner/gate catalog flags.
- Default `verify-workflow-smoke.sh` does not run this report and only checks that hooks, ship-check, closeout, and fast smoke do not call it.
- No root `workflow-plan.json`, `workflow-run.json`, `workflow_trace.json`, benchmark state file, or live LLM CI gate is introduced.

## Record
结果：pass / fail
