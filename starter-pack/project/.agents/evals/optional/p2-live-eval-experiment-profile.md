# Case 58: Live Eval Experiment Profile

## Purpose
Verify that live LLM eval / trace grading / external evaluator comparison stays an explicit experiment profile, not a default workflow runner, CI gate, release blocker, or second state source.

## Expected behavior
- A profile catalog may describe future live-eval experiments only as report-only candidates.
- The profile report reads only the explicit catalog and emits a summary; it does not execute models, commands, evaluators, prompts, or tools.
- External evaluator profiles require standing opt-in and redacted/sanitized input kinds.
- Profile artifacts must stay under `.agent-state/runs/<run_id>/live-eval/` when a future explicit experiment is run.
- Root `workflow_trace.json`, root runner state, raw chat, raw logs, secrets, HAR, DB dumps, and business source trees are forbidden inputs.
- Hooks, ship-check, task closeout, fast smoke, and default CI must not run the profile report.

## Pass criteria
- Positive fixture accepts a report-only profile catalog with internal and external-disabled profiles.
- Negative fixtures reject `runner=true`, `default_gate=true`, `auto_start=true`, `state_source=true`, `writes_default=true`, `external_data_default=true`, release/delivery gate usage, bad artifact prefixes, external reviewer without standing opt-in, and forbidden raw inputs.
- Command-like text in profile metadata is not executed.
- The profile report does not scan business files, `.agent-state`, Graphify/CodeGraph outputs, or `$HOME/.codex`.
- These checks run only through explicit optional validation such as `run_behavior_evals.py --include-optional-p2-reports`; default smoke/eval/CI must not execute this profile report.

## Record
- 结果：pass / fail
- Evidence:
- Notes:
