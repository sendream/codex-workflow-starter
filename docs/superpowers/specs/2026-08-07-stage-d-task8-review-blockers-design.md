# Stage-D Task 8 Review Blockers Design

## Scope

This change closes only F82 and F83 in the Stage-D private deployment evidence
runner. It changes neither the deployed Stage-D Runtime nor `starter-pack/`
base, full, or global profiles. Task 9, Provider access, Canary, Screen,
Formal, M0 inheritance, and production remain blocked.

## F82: exact implementation-commit binding

The source-review record remains reviewer-owned, but the runner must no longer
accept any syntactically valid 40-hex commit. The expected implementation
commit is supplied by the root/operator invocation as a required CLI value and
is copied into `RunnerConfig`. `_parse_review_record()` validates both values as
lowercase 40-hex and requires byte-for-byte equality.

The expected commit must not be compiled into the reviewed runner: doing so
would create a self-referential commit problem. Omitting the CLI value, using a
malformed value, or presenting a PASS record for any other commit fails closed
before child execution and before an immutable evidence bundle is published.

## F83: runtime child-output hard cap

The runner must limit Candidate verifier stdout and stderr while the child is
running, not after the child exits. Both streams share one bounded output
budget equal to `_MAX_CHILD_STREAM_BYTES`; neither individual stream nor their
combined persisted bytes may exceed that value.

The production executor launches the child with stdout/stderr pipes. The
parent drains both pipes concurrently, writes only bytes still inside the
budget to the root-owned evidence files, and immediately terminates, reaps,
and confirms disappearance of the entire child process group when the budget
would be exceeded. The frozen execution record reports:

```text
child_completion=output-limit-exceeded
child_process_group_termination=confirmed
executor_error_code=child-output-too-large
```

Injected test executors receive bounded stream sinks using the same shared
budget. They cannot make the frozen files exceed the configured cap; their
synthetic overflow is recorded as `child-output-too-large` without claiming a
real process-group termination.

Deadline, supervisor-error, partial-output preservation, transcript parsing,
source postflight, and immutable-bundle behavior remain unchanged.

## Verification contract

The change is accepted only when all of the following are fresh:

1. A mismatched but canonical review commit is rejected before execution.
2. The CLI requires the expected implementation commit.
3. Synthetic and real subprocess overflows leave persisted bytes at or below
   the cap.
4. A real overflowing subprocess and its descendants are killed and reaped.
5. Existing focused, full, compile, self-check, frozen-diff, and cache-absence
   checks pass.
6. A new isolated reviewer returns PASS for the newly frozen implementation
   commit and creates the reviewer-owned Task 8 record.

Any source change after that review invalidates the record and keeps Task 9
blocked.
