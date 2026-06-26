# Bounded Next-Step Loop Appendix

> Snippet only. Copy this section into root `progress.md` only when a user has already authorized a bounded next action or guided loop for the current active task. This is not task state by itself, not a runner, not automation, and not release / deploy / push / DB / external-write authorization.

## Bounded Next-Step Loop
| item | value |
|---|---|
| mode | off / single-next-action / guided-loop |
| authority | not-needed / user-approved-current-task / explicit-user / task-authorized / session-authorized |
| allowed_next_actions | not-needed / 1-3 concrete actions inside the current active task |
| verification | not-needed / exact test, validator, smoke, manual QA, or artifact check for each iteration |
| stop_conditions | not-needed / stop if validation fails, same error repeats, scope expands, evidence is insufficient, requirements become ambiguous, or release/deploy/push/DB/external-write is needed |
| max_iterations | 0 / 1 / 2 / 3 |
| prohibited_actions | release / deploy / push / DB write / external-write / secrets / out-of-scope files |

## Bounded Loop Iteration Log
| iteration | action | observation | verification | decision |
|---:|---|---|---|---|
| 1 | not-started | not-needed | not-needed | stop / continue / ask-user |
