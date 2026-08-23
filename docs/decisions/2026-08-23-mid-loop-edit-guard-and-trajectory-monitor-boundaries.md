# Bound Mid-loop Edit Guards And Trajectory Monitoring

Status: accepted
Superseded by: none

## Problem

The full profile only guards `Bash` before execution. A direct `apply_patch` edit can therefore reach sensitive paths without the command guard, and an explicitly recorded `review-only`, `plan-only`, or revoked write boundary is checked only after implementation evidence exists. The same runtime has no bounded signal for repeated failed commands or repeated edits that never reach a successful verification step, so a model can remain procedurally compliant while making no progress.

These gaps do not justify a scheduler, a second model, a persistent trajectory ledger, or parsing user language for authorization. They require narrow defenses around the official edit path and short-lived deterministic counters. The design must also preserve a valid transition from an explicit read-only state to user-authorized implementation; otherwise the guard would block the `progress.md` update needed to record that authorization.

## Decision

Implement the following only in the full profile; the base profile remains hook-free.

1. Add a pre-edit adapter for the official `apply_patch` event. A single path-policy owner classifies normalized Add, Update, Delete, and Move targets; the Bash and edit guards remain channel-specific adapters and do not claim equivalent parsing. Sensitive paths warn by default and block only under the existing strict flag. `.env.example`, `.env.sample`, and `.env.template` are silent exceptions.
2. Keep the unconditional hardline set narrow. It covers direct textual mutation of Git-managed state (`HEAD`, `index`, `objects/**`, `refs/**`, `logs/**`, `packed-refs`, and rebase/merge transaction state) and patch content containing a private-key entity marker. `.git/config`, `.git/hooks/**`, `.git/info/**`, key-like filenames, and certificate extensions stay in warn/strict. A hardline expansion requires path-specific pilot evidence; directory- or extension-wide promotion is not allowed.
3. Add a separate pre-edit authorization guard. It activates only when `progress.md#Review / Audit Boundary` explicitly records `Mode=review-only`, `Mode=plan-only`, or `Write authorization=revoked`; missing state, unavailable files, and unrecognized values do not activate it. It blocks official edit tools as defense in depth, while `validate-review-authorization.py` remains the authoritative all-channel closeout check. A controlled transition operation may update only the Review / Audit Boundary in `progress.md`; no business file may share that edit, and subsequent source edits require the complete authorization tuple to pass the existing validator. Hook code never classifies authorization from user prose.
4. Add a warn-only trajectory monitor with no second LLM. Signal one fires after the same working-directory command, normalized only by trim and whitespace collapse, returns nonzero three consecutive times. Signal two fires after five successful edits to the same file in one user-prompt epoch without a successful recognized verification command. Each signal cools down for five relevant events and emits at most twice per epoch.
5. Reset the monitor at `SessionStart` and increment/reset its epoch on `UserPromptSubmit` without reading prompt text. Any busy-skip, corrupt state, or observable event gap invalidates and clears the window before later counting. Persist only bounded counters and digests through same-directory temporary-file replacement; never store raw prompts, commands, patches, or tool output.
6. Recognize verification conservatively. Prefer one safe backtick code span from the existing Build/Test command fields, without making backticks a bootstrap requirement; reject spans with placeholders, newlines, shell control operators, or multiple commands. Otherwise use a small high-confidence built-in prefix set. Match only exact commands or space-boundary extensions, and reset the edit streak only after a successful post-tool result. If neither source is usable, disable the edit-streak signal; that fail-open state cannot support PASS, authorization, or evidence.

Scope-control consumption is deferred. Do not parse the free-form Execution Table or change G04 until a reproducible scope-drift incident justifies an exact path/prefix plus `modify / protect` contract.

The trajectory thresholds are pilot parameters. After ten applicable complex/high samples, remove or narrow the monitor if it never changes the next step, if manual review finds more than 20% false positives, or if it measurably reduces task success. Reuse the existing candidate/pilot process; do not add a dashboard or long-lived trajectory record.

## Alternatives considered

- Keep edit safety as model discipline plus closeout validation: avoids hook work but leaves `apply_patch` and explicit read-only transitions without timely defense.
- Hard-block all `.git/`, `.pem`, `.p12`, and `.pfx` targets: simple but rejects legitimate `.git/info/exclude`, repository hook/configuration maintenance, public certificates, and test containers. The narrower hardline set preserves controlled maintenance.
- Parse user prompts to infer authorization or intent: could remove the transition step, but natural-language authorization classification is ambiguous, privacy-sensitive, and conflicts with the recorded G00/G03 authority path.
- Parse the free-form Scope Control table now: would surface drift earlier, but current values are not a reliable machine contract and would either stay mostly inactive or create false blocks.
- Add an LLM advisor, strict plan lock, or persistent trajectory dashboard: may produce richer interventions, but creates a scheduler/observation surface and recurring token cost. Deterministic warn-first counters are sufficient for the first pilot.

## Consequences

Full-profile users gain earlier warnings for sensitive edits and stalled loops, plus a fail-closed primary edit path for explicit no-write states. Older runtimes that do not emit the edit event retain current behavior rather than failing installation. The guards are defense in depth: shell or arbitrary programmatic writes cannot be exhaustively classified, so closeout validators and user authorization remain authoritative.

The implementation must characterize the real hook payload before relying on fields, share patch-header parsing between the sensitive and authorization adapters, and preserve a narrow authorization-transition escape. New hook events add manifest, renderer, merge-warning, runtime documentation, behavior-eval, and coverage-digest maintenance, but do not change the base profile or create durable task telemetry.
