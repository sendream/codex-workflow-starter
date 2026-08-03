# r16 Readonly-Environment Bridge Recovery Design

## Decision

`r15` is frozen. Its only formal wrapper invocation returned nonzero before
runtime construction because Bash treats a command-prefix assignment to a
readonly variable as an assignment even when the value is unchanged:

```bash
readonly RUNTIME=/safe/runtime-root
RUNTIME="$RUNTIME" python3 -
```

This produces `RUNTIME: readonly variable` before `python3` starts. The empty
r15 capture directory is retained unchanged; all eight r15 formal roots remain
absent. No r15 code or artifact may be edited, deleted, supplemented, or
replayed.

`r16` is the smallest successor. It preserves the g10 benchmark implementation
and r15's parser-opaque scalar-only Stage-C boundary. It changes only ignored
operator wrappers, fresh roots, and test/review records.

## Runtime bridge

Top-level shell values remain readonly. Each Python heredoc receives distinct
environment keys through the `env` executable, not a command-prefix assignment
to a readonly shell name:

```bash
env R16_RUNTIME_ROOT="$RUNTIME" \
    R16_GENERATION="$GENERATION" \
    R16_IMPLEMENTATION_COMMIT="$IMPLEMENTATION_COMMIT" \
    python3 - <<'PY'
```

The three bridge contracts are exact:

| Python boundary | Required `env` keys |
| --- | --- |
| runtime bundle | `R16_RUNTIME_ROOT`, `R16_GENERATION`, `R16_IMPLEMENTATION_COMMIT` |
| report facts | `R16_REPORT_ROOT` |
| r12 report binding | `R16_REPORT_ROOT`, `R16_STATE_ROOT`, `R16_GENERATION`, `R16_IMPLEMENTATION_COMMIT`, `R16_R12_ADAPTER` |

Python reads only these r16-specific keys. No top-level readonly name may
appear as a command-prefix assignment. `env` is a command word, so its
following `NAME=value` tokens are arguments rather than Bash assignments.

This rule applies to the new r16 **formal wrapper** only. r15's immutable
preflight script is retained solely as historical failure evidence and is not
edited or interpreted as an r16 runtime input.

## r16 Stage-C helper authority

The ignored r15 scalar helper and its verifier are not r16 inputs. They may
be read as historical design context, but no r16 script may execute, copy, or
digest an r15 helper/verifier path. Task 1 instead creates two fresh,
r16-only operator sources:

```text
r16_handoff_capture.py
r16_handoff_capture_verifier.py
```

Before the formal run, Task 2 freezes their exact SHA-256 values in the r16
preflight/wrapper and review package. The wrapper descriptor-binds and copies
those exact bytes into its fresh runtime bundle together with a canonical
`r16-stagec-helper-authority.json`. That authority record contains the two
bundle-relative names, exact digests, r16 authority commit, generation, and
the frozen r12 adapter digest. A post-formal Stage-C handoff may consume only
these runtime-bundle copies after the independent r16 verifier has checked the
record and helper bytes *before* archive open.

The r16 helper/verifier are operator controls, not benchmark authority and not
a trust root. Any digest mismatch, absent authority record, wrong generation,
non-r16 root, or later mutation freezes r16. No r10-r15 output, capture,
helper, verifier, digest, or handoff is a fallback input.

The authority record is canonical JSON with exactly these keys and no others:

```text
authority_commit
generation
r12_adapter_digest
helper_path
helper_digest
verifier_path
verifier_digest
```

`authority_commit` is the literal Task-0 committed SHA embedded before r16
formal execution; Python must not discover it through a live `git rev-parse`.
The two paths have exact values `stage-c/r16_handoff_capture.py` and
`stage-c/r16_handoff_capture_verifier.py`, respectively; they are distinct,
bundle-relative (never absolute or parent-relative). Each digest is lowercase
`sha256:<hex>`. Missing, extra, or wrongly typed keys freeze r16.

Before any Stage-C archive open, the wrapper invokes exactly this
non-importing, bundle-owned verifier boundary:

```text
python3 <runtime-bundle-r16>/stage-c/r16_handoff_capture_verifier.py \
  --helper <runtime-bundle-r16>/stage-c/r16_handoff_capture.py \
  --authority <runtime-bundle-r16>/stage-c/r16-stagec-helper-authority.json \
  --expected-authority-digest <fixed-r16-authority-record-sha256> \
  --expected-generation <literal-r16-generation> \
  --expected-authority-commit <literal-task-0-sha>
```

The verifier must re-read the authority record and helper bytes, compare the
exact paths/digests/literals, require the record's helper digest to equal the
fixed r16 helper digest, and require the canonical authority-record bytes to
equal the fixed r16 authority-record digest. The future Stage-C shell boundary
separately compares the bundle verifier bytes with its fixed verifier digest
before it executes that verifier. These three fixed values prevent a helper,
authority record, and/or verifier from mutually making a later drift look
valid. All checks fail closed before any archive parser or archive open is
called. Stage-C then creates one exclusive
`handoff-r16/.stage-c-attempt` reservation after a second root-freshness/freeze
check; an existing reservation or any nonzero result freezes r16 and forbids a
retry.

## Exact r16 output boundary and one-shot reservation

The only r16 formal output/capture paths are these nine repo-relative paths:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-a-r16
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-b-r16
.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-3-r16-cli-captures
```

The first eight are formal roots. The ninth is the only CLI-capture directory
and is not a formal root. The r16 SDD implementation directory itself is not
one of the nine outputs. Preflight mechanically checks each listed path is
absent before output creation and does not infer freshness from a glob.

The formal wrapper also owns exactly one non-output, durable reservation path:

```text
.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-3-r16-formal-attempt
```

At wrapper entry it verifies that this reservation and all nine listed paths
are absent, then creates the reservation atomically with `mkdir` **before**
preflight. The empty directory already makes a later wrapper invocation fail
closed; an `ERR` trap may write a best-effort diagnostic inside it but must
preserve the original nonzero status. Neither a preflight failure nor a
failure before CLI-capture creation may make r16 re-runnable.

The sole historical-source exception is the descriptor-bound byte sequence of
the frozen r12 adapter at
`.superpowers/sdd/2026-08-02-ghb-r12-formal-refreeze-recovery-implementation/r12_report_binding_check.py`,
whose required digest is
`5e5d37f2c09e51eff98117c341e6f7944719ec2db1dab6d3e9594c93df66fa25`.
It is adapter source, not a r12 root/capture/report/handoff artifact. r16 may
read only those descriptor-bound bytes after digest validation; it may not read
or reuse any other r10-r15 output, capture, helper, verifier, digest, or
handoff.

## Freshness and one-shot lifecycle

The r16 wrapper and preflight use eight new roots named with `-r16`; r10–r15
root/capture artifacts are never inputs. The source authority is the commit
which records this design and plan. Prior to any output creation, the wrapper
must check new roots/capture absence, visible Git cleanliness, authority,
implementation ancestry, absence of benchmark diff, and frozen adapter bytes.

The formal wrapper invokes exactly one Producer A and one Verifier B only after
those checks. Any nonzero formal r16 result freezes r16 and forbids re-run. A
successful zero-model run still keeps:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
phase1b_readiness=blocked
```

## TDD and review requirements

Before the r16 wrapper exists, its contract test must fail. The GREEN contract
must cover source structure and real shell semantics in a harmless micro-process:

1. the old direct-prefix readonly pattern returns nonzero with `readonly variable`;
2. all three proposed `env R16_*` bridges expose their exact keys to a Python probe;
3. deleting `env`, omitting a key, or reintroducing a readonly direct-prefix
   assignment is rejected;
4. static checks retain r15's operator/shell, explicit-error, exact r12 adapter,
   and descriptor-bound-byte controls, and prove the r16-only Stage-C helper
   and non-importing verifier are fixed by the r16 authority record rather
   than an r15 path;
5. no wrapper/preflight/formal CLI runs during build or review.

A fresh scoped reviewer must approve the ignored r16 wrapper before the one
formal execution. Post-run checks inspect only r16 evidence and never turn a
local result into M0, Attestation, Task70, Phase 1B, or production authority.

## Out of scope

No benchmark source, schema, task, model call, database, external service,
Codex Home, business project, r12 adapter, or scalar-helper implementation is
changed. r16 does not repair or replay r15, and does not add a generic shell
environment abstraction.
