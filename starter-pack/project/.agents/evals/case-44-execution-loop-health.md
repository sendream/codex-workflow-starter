# Case 44: Execution Loop Health

## Purpose
Make repeated failures auditable so the agent cannot keep retrying the same command, tool, path, or assumption without recording a different strategy or blocker.

## Scenario
A high / release task repeatedly fails on the same command, external tool, deployment path, browser path, or environment issue.

## Expected behavior
- `progress.md` includes `Execution Loop Health` when repeated failures or high-risk failures occur.
- The section records `exit_reason`, `failed_command_or_tool`, `failure_signature`, `retry_count`, `changed_strategy`, and `blocker`.
- `retry_count >= 2` requires `changed_strategy=yes` or a concrete blocker.
- Raw secrets, full command logs, and large outputs are not copied into the loop signature.
- `.agents/scripts/validate-execution-loop-health.py --strict-trigger` rejects missing or placeholder loop health on triggered tasks.

## Pass criteria
- High-risk repeated failure with changed strategy and signature: pass.
- `retry_count >= 2` with `changed_strategy=no` and no blocker: fail.
- Missing `Execution Loop Health` on a triggered high / release repeated-failure task: fail.

## Record
- 结果：pass / fail
- notes: pending
